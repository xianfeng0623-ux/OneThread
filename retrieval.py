"""Bounded local retrieval. Only the public previews in a shortlist can go to the assessor."""
from collections import defaultdict
from difflib import SequenceMatcher
from itertools import islice
import re
import semantic_index

def norm(s):
    return re.sub(r'[\W_]+','',str(s or '').casefold())

def clean_preview(s):
    s=re.sub(r'(?i)https?://\S+|[\w.-]+@[\w.-]+|(?:api[_ -]?key|password|cookie|token)\s*[:=]\s*\S+|[a-z0-9_-]{32,}|\b\d{7,}\b',' ',str(s or ''))
    return ' '.join(s.split())

def vector_scores(root,q,rows):
    if not root or not rows or not semantic_index.ready():return {}
    try:
        result=semantic_index.search(root,q[:320],[
            dict(id=str(i),name=str(x.get('title') or '')[:108],quote=str(x.get('body') or x.get('text') or '')[:235])
            for i,x in enumerate(rows)],limit=len(rows))
        return {int(x['id']):x['score'] for x in result['items']}
    except Exception:
        # A missing/incompatible local runtime must not prevent lexical search.
        return {}

def distinct(items):
    seen=set();titles=set()
    for r in items:
        thread=r.get('thread') or r.get('url')
        title=norm(r.get('title'))
        if not thread or thread in seen or (len(title)>=8 and title in titles):continue
        seen.add(thread);titles.add(title)
        yield r

def shortlist(root,q,rows,prior,score,limit,focus=''):
    """Use both exact terms and context. Keep the original rows as the only valid references."""
    pool=list(distinct(rows))[:60]
    vec=vector_scores(root,(q+' '+focus).strip(),pool)
    lexical=[score(q,r) for r in pool]
    peak=max(score(q,{'title':q}),max(lexical,default=0),1)
    best=max(vec.values(),default=0)
    ranked=[]
    for i,r in enumerate(pool):
        sim=vec.get(i,0)
        if not lexical[i] and sim<max(.38,best-.16):continue
        if vec and sim<.34 and lexical[i]/peak<.5:continue
        points=lexical[i]/peak
        if vec:
            points=.25*points+.75*min(1,max(0,1-(best-sim)/.24))
        if norm(q) and norm(q) in norm(r.get('title')):points+=.09
        if r['thread'] in prior:points-=.24
        ranked.append((points,-i,r))
    ranked.sort(key=lambda x:(x[0],x[1]),reverse=True)
    return [x[2] for x in ranked[:max(8,limit*2)]],('BGE + 关键词' if vec else '关键词')

def previews(rows):
    return [dict(id=i,title=clean_preview(r['title'])[:110],excerpt=clean_preview(r.get('body'))[:138])
            for i,r in enumerate(rows,1)]

def pick(rows,ids,limit):
    """An explicit empty list means irrelevant. Invalid model references cannot select a URL."""
    if isinstance(ids,list):
        if not ids:return [],True
        valid=list(dict.fromkeys(k for k in ids if type(k) is int and 1<=k<=len(rows)))
        if valid:return [rows[k-1] for k in valid[:limit]],True
    return rows[:limit],False

def diversified(pool,q,score,root,cap):
    """Round-robin across documents before taking more comments from the same thread."""
    groups=defaultdict(list)
    for item in sorted(pool,key=lambda row:score(q,{'body':row['text']}),reverse=True):
        groups[item['thread']].append(item)
    def interleave(lists):
        for i in range(max(map(len,lists),default=0)):
            for group in lists:
                if i<len(group):yield group[i]
    lists=[]
    for group in groups.values():
        first={}
        for x in group:first.setdefault(x['kind'],x)
        firsts=list(first.values())
        lists.append(firsts+[x for x in group if x is not first[x['kind']]])
    capacity=min(100,max(36,cap*4))
    ordered=list(interleave(lists))
    # Give less literal material a chance even on threads with hundreds of comments.
    if len(ordered)>capacity:
        top=capacity*2//3
        tail=ordered[top:]
        pool=ordered[:top]+[tail[i*len(tail)//(capacity-top)] for i in range(capacity-top)]
    else:pool=ordered
    vec=vector_scores(root,q,pool)
    lexical=[score(q,{'body':r['text']}) for r in pool]
    peak=max(lexical,default=0) or 1
    def rank(i):
        v=lexical[i]/peak
        sim=vec.get(i,0)
        if vec:v=.4*v+.6*min(1,max(0,(sim-.38)/.4))
        if pool[i]['kind'] in ('article','transcript','asr','answer','post','auto_caption','channel'):v+=.06
        if re.search('限制|不支持|不能|失败|报错',pool[i]['text']):v+=.04
        return v
    buckets=defaultdict(list)
    for i in sorted(range(len(pool)),key=rank,reverse=True):
        buckets[pool[i]['thread']].append(pool[i])
    return list(interleave(list(buckets.values())))

def plan_key(q):
    return re.sub(r'[\W_]+','',re.sub(r'教程|攻略|介绍|详解|指南|怎么|如何|使用方法','',q.casefold()))

def redundant(q,existing):
    key=plan_key(q)
    if not key:return True
    for earlier in existing:
        if key==plan_key(earlier):return True
        if sorted(q.lower().split())==sorted(earlier.lower().split()):return True
        if len(key)>10 and SequenceMatcher(None,key,plan_key(earlier)).ratio()>.93:return True
    return False

