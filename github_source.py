"""Read-only, unauthenticated GitHub REST reader for repositories and issue threads."""
import base64
import binascii
import json
import re
import time
from urllib.parse import quote
import httpx
import retrieval

NAME=re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}')
def valid(name):
    return isinstance(name,str) and NAME.fullmatch(name) and name.split('/')[-1] not in ('.','..')

def prose(text):
    """No code execution or external content fetching. Prefer explanatory paragraphs."""
    s=str(text or '')[:180000].replace('\r','')
    s=re.sub(r'<!--.*?-->|(?ms:^ *[~\x60]{3}.*?^ *[~\x60]{3} *$)',' ',s,flags=re.S)
    s=re.sub(r'!\[[^\]]{0,512}\]\([^)]{0,2000}\)|<[^>\n]{1,700}>',' ',s)
    s=re.sub(r'\[([^\]\n]{1,250})\]\([^\)\n]{1,1800}\)',r'\1',s)
    s=re.sub(r'(?i)(?:github_pat_|gh[pousr]_|sk-)[A-Za-z0-9_\-]{15,}|(?:authorization|api[_-]?key|password|access_token)\s*[:=]\s*\S+','[已隐藏]',s)
    return re.sub(r'\n{3,}','\n\n',s).strip()[:60000]

class GitHubReader:
    def __init__(self,folder):
        self.file=folder/'github-quota.json'
        try:self.until=json.loads(self.file.read_text('utf8'))
        except (OSError,ValueError):self.until={}
    def defer(self,key,seconds):
        self.until[key]=time.time()+min(86400,max(5,seconds))
        try:self.file.write_text(json.dumps(self.until),encoding='utf8')
        except OSError:pass
    def fetch(self,q,alive,note,prior,score,cfg=None,index_root=None):
        cfg=cfg or {}
        depth=cfg.get("depth",3)
        docs=[];log=[];errors=[]
        def record(part,n,err='',url=''):
            log.append(dict(site='github',op='github-public',q=q,read=part,n=n,error=err,ref=url))
            if err:errors.append(err)
        def finish():return dict(rows=docs,log=log,errors=errors)
        def get(path,label,params=None,optional=False):
            if not alive():raise InterruptedError
            key='search' if path.startswith('/search/') else 'core'
            until=max(self.until.get(key,0),self.until.get('all',0))
            if until>time.time():
                record(label,0,'GitHub 暂缓到 '+time.strftime('%H:%M',time.localtime(until)))
                return
            note('GitHub · '+label+' · '+q)
            try:
                with client.stream('GET',path,params=params) as res:
                    remaining=res.headers.get('x-ratelimit-remaining')
                    if remaining=='0' or res.status_code in (403,429):
                        reset=int(res.headers.get('x-ratelimit-reset','0'))
                        seconds=int(res.headers.get('retry-after','60'))
                        self.defer(key if remaining=='0' else 'all',max(seconds,reset-int(time.time())+2) if remaining=='0' else seconds)
                    if res.status_code in (403,429):
                        record(label,0,'GitHub 暂缓请求');return
                    if res.status_code in (404,410) and optional:
                        record(label,0);return
                    if res.status_code!=200:
                        record(label,0,'GitHub HTTP '+str(res.status_code));return
                    raw=bytearray()
                    for chunk in res.iter_bytes():
                        if not alive():raise InterruptedError
                        raw.extend(chunk)
                        if len(raw)>2_000_000:record(label,0,'超出读取大小');return
                    return json.loads(raw)
            except (httpx.HTTPError,ValueError) as ex:
                record(label,0,'GitHub '+type(ex).__name__)
                self.defer('all',45)
        with httpx.Client(base_url='https://api.github.com',follow_redirects=False,timeout=httpx.Timeout(14,connect=7),
                          headers={'User-Agent':'ShiwenDesktop','Accept':'application/vnd.github+json'}) as client:
            exact=re.fullmatch(r'(?:https?://github\.com/)?([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/?',q.strip())
            if '_selection' in cfg:
                log.extend(cfg['_lookup'])
                items=[r['repo'] for r in cfg['_selection']]
            elif exact and valid(exact[1]):
                hit=get('/repos/'+exact[1],'仓库')
                items=[hit] if hit else []
            else:
                phrase=' '.join(re.findall(r'[\w.+#-]+',q))[:100]
                if not phrase:return finish()
                hits=get('/search/repositories','仓库搜索',{'q':phrase,'per_page':8})
                if not isinstance(hits,dict):return finish()
                items=hits.get('items') or []
            items=[r for r in items if isinstance(r,dict) and valid(r.get('full_name')) and not r.get('private') and not r.get('disabled')]
            def rank(r):
                name=r['full_name']
                points=score(q,dict(title=name,body=r.get('description','')))
                return (not r.get('archived'),not r.get('fork'),points,name not in prior,r.get('stargazers_count',0))
            if not items:
                if not errors:record('仓库搜索',0)
                return finish()
            if '_selection' not in cfg:
                record('匹配公开仓库',len(items))
                if not exact:
                    previews=[dict(thread=x['full_name'],title=x['full_name'],body=x.get('description') or '',repo=x)
                              for x in sorted(items,key=rank,reverse=True)]
                    matches,method=retrieval.shortlist(index_root,q,previews,prior,score,depth,cfg.get('_focus',''))
                    log[-1].update(sample=len(items),relevant=len(matches),method=method)
                    if cfg.get('_discover') and matches:
                        return dict(candidates=matches,rows=[],log=log,errors=errors)
                    items=[r['repo'] for r in matches]
            for repo in items[:depth]:
                if not alive():raise InterruptedError()
                if max(self.until.get('all',0),self.until.get('core',0))>time.time():
                    record('读取仓库',0,'GitHub 暂缓请求');break
                start=len(docs)
                name=repo['full_name'];url='https://github.com/'+name;api='/repos/'+name
                def add(kind,key,title,body,link,at):
                    value=prose(body)
                    if not value:return 0
                    docs.append(dict(source='github',uid=name+':'+key,thread=name,parent=None,kind=kind,
                                     part=None,title=(name+' · '+title)[:240],url=link,start=None,end=None,published=at,body=value))
                    return 1
                readme=get(api+'/readme','项目说明',optional=True)
                if isinstance(readme,dict):
                    try:
                        raw=base64.b64decode(readme['content']).decode('utf8','replace')
                        path=quote(str(readme.get('path','README.md')),safe='/')
                        link=url+'/blob/'+quote(repo.get('default_branch') or 'HEAD',safe='')+'/'+path
                        n=add('article','readme','README',raw,link,None)
                        record('项目说明',n,url=link)
                    except (KeyError,TypeError,ValueError,binascii.Error):record('项目说明',0,'项目说明格式不支持')
                if repo.get('has_issues',True):
                    threads=get(api+'/issues','议题',dict(state='all',per_page=20,sort='updated'),True)
                    if isinstance(threads,list):
                        threads=[x for x in threads if isinstance(x,dict) and not x.get('pull_request') and type(x.get('number'))==int]
                        def issue_rank(x):
                            return score(q,x),x.get('comments',0)
                        threads.sort(key=issue_rank,reverse=True)
                        usable=[x for x in threads if exact or score(q,x)>0][:2]
                        count=0
                        for item in usable:
                            num=str(item['number']);title=str(item.get('title') or '')
                            count+=add('post','issue:'+num,title,item.get('body'),url+'/issues/'+num,item.get('created_at'))
                        record('相关议题',count,url=url+'/issues')
                        discussion=next((v for v in usable if v.get('comments')),None)
                        if discussion:
                            num=str(discussion['number']);link=url+'/issues/'+num
                            answers=get(api+'/issues/'+num+'/comments','议题回复',dict(per_page=15),True)
                            if isinstance(answers,list):
                                cnt=sum(add('comment','reply:'+str(a['id']),str(discussion.get('title','')),a.get('body'),
                                            link+'#issuecomment-'+str(a['id']),a.get('created_at')) for a in answers if type(a.get('id'))==int)
                                record('议题回复',cnt,url=link)
                if cfg.get('_partial') and len(docs)>start:cfg['_partial'](docs[start:])
        return finish()
