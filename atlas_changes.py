"""Local, versioned corrections and approval of changes to existing placements."""
from copy import deepcopy
from verification import clean,canonical,fp,now,query

def delta(before,after):
    rows=[]
    for n in sorted(set(before)|set(after)):
        a,b=before.get(n,[]),after.get(n,[])
        if a!=b:rows.append(dict(name=n,old=a,new=b))
    return rows

def review_needed(before,after):
    # A new leaf is harmless. Replacing an existing path (including a split)
    # or retiring a cross-reference requires a preview.
    return any(not after.get(n) or old[0]!=after[n][0] or any(p not in after[n] for p in old)
               for n,old in before.items() if old)

def manual_path(path):
    if not isinstance(path,list) or not path or sum(len(x) for x in path if isinstance(x,str))>2048:raise ValueError('请填写领域名，路径总长不超过 2048 字')
    if any(not isinstance(p,str) or not 1<=len(p.strip())<=32 or not query(p) or
           any(k in p for k in '<>{}\n') for p in path):raise ValueError('每级请使用简短的公开领域名称')
    path=[clean(p,32) for p in path]
    if len(set(map(canonical,path)))!=len(path):raise ValueError('同一路径不能重复领域名')
    return path

def change_primary(paths,path):
    return [path]+[p for p in paths[1:] if canonical(p[0])!=canonical(path[0])]

class Corrections:
    def pending(self):
        return self.data.get('pending')

    def check_version(self,d):
        if d.get('knownAtlas')!=self.data['current']['id']:
            raise ValueError('分类已被更新，请重新打开。')

    def preview(self,d):
        self.check_version(d)
        p=self.pending()
        if not p or p['current']['id']!=d.get('proposal'):raise ValueError('待确认的分类已更新。')
        return dict(changes=delta(self.data['current']['items'],p['current']['items']),
                    summary=p['current']['summary'],at=p['current']['at'])

    def resolve(self,d):
        self.check_version(d)
        p=self.pending()
        if not p or p['current']['id']!=d.get('proposal'):raise ValueError('已处理或过期的预览。')
        if type(d.get('accept'))!=bool:raise ValueError('请选择是否应用')
        if d['accept']:
            # If a record has been edited, removed or lost authorization since
            # generation, its stale proposal must not be published.
            docs=self.catalog_now()
            if p['snapshot']!={n:fp(rows) for n,rows in docs.items()}:
                raise ValueError('资料或访问范围有变化，请放弃旧提案后重新整理。')
            current=dict(p['current'],at=now())
            prior=[self.data['current']]+self.data['previous']
            updated=dict(current=current,seen=p['seen'],previous=prior[:2])
        else:
            updated=dict(self.data,seen=p['snapshot'])
            updated.pop('pending')
        self.seq+=1
        self.save(updated)
        self.status='已确认分类变更' if d['accept'] else '已保留原分类'

    def suggest(self,d):
        self.check_version(d)
        name=d.get('name')
        docs=self.catalog_now()
        if not isinstance(name,str) or name not in docs:raise ValueError('当前资料未进入可整理的公开分类范围。')
        cur=self.data['current']
        items=cur['items']
        def current(n):
            return items.get(n) or [[label for label in docs[n][0][:2] if label]]
        orig=current(name)
        def match(n):
            if n in cur.get('pins',{}) or n==name:return False
            p=current(n)[0]
            return bool(p) and p==orig[0]
        neighbors=sorted(n for n in docs if match(n))
        return dict(name=name,paths=orig,group=[dict(name=n,paths=current(n)) for n in neighbors],
                    pinned=name in cur.get('pins',{}),stamp=fp(name,orig,neighbors,docs[name]))

    def correct(self,d):
        from taxonomy import revision
        self.check_version(d)
        if self.pending():raise ValueError('请先处理待确认的地图变更。')
        info=self.suggest(d)
        if d.get('stamp')!=info['stamp']:raise ValueError('同类资料已发生变化，请重新预览。')
        name=info['name']
        target=d.get('also',[])
        if not isinstance(target,list) or any(not isinstance(n,str) for n in target) or not set(target)<={n['name'] for n in info['group']}:
            raise ValueError('请只选取预览中的同类概念。')
        cur=self.data['current']
        next_map=deepcopy(cur)
        pins=next_map.setdefault('pins',{})
        release=d.get('release') is True
        if release and (target or not info['pinned']):raise ValueError('仅可解除当前手工位置。')
        if not release:
            path=manual_path(d.get('path'))
            for n in [name,*target]:
                existing=next_map['items'].get(n,[])
                next_map['items'][n]=change_primary(existing,path)
                pins[n]=dict(at=now(),origin=name,previous=existing[:1],path=path)
                reasons=next_map.get('reasons',{}).get(n,{})
                reasons.pop(path[0],None)
        else:
            pins.pop(name)
        summary='解除固定 · '+name if release else '手动归类 · '+name+(' 等 '+str(1+len(target))+' 项' if target else '')
        next_map.update(id=revision(),at=now(),summary=summary)
        seen=dict(self.data['seen'])
        if release:seen.pop(name,None)
        self.seq+=1
        self.save(dict(current=next_map,previous=([cur]+self.data['previous'])[:2],seen=seen))
        self.status=summary
