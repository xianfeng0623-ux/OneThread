"""Public source readers. Private Telegram chats and group membership are never queried."""
import asyncio,datetime as dt,html,json,re,time,os,threading
from urllib.parse import urlsplit,urljoin
import httpx
from bs4 import BeautifulSoup
import source_accounts as accounts
import retrieval
import public_forums as forums
LABEL={'youtube':'YouTube','reddit':'Reddit','hackernews':'Hacker News',**forums.LABEL,'v2ex':'V2EX','telegram':'Telegram 公开频道'}
NO_ACCOUNT='还没有设置公开频道，请在来源与数据中填写频道用户名'
AGENT='Shiwen/1.0 (public research reader)'
class ReadError(Exception):pass
def get(url,*,category=None,**params):
    with httpx.stream('GET',url,params=params or None,headers={'User-Agent':AGENT},timeout=12,follow_redirects=False) as res:
        if category and res.status_code in (301,302,307,308):
            base,number,valid=category
            target=urljoin(url,res.headers.get('location',''))
            if not re.fullmatch(re.escape(base)+r'/c/(?:[a-zA-Z0-9_-]+/){1,6}'+re.escape(number)+r'\.json',target):
                raise ReadError('论坛板块地址不匹配')
            if not valid():raise InterruptedError()
            return get(target)
        if url.startswith('https://linux.do/') and res.status_code in (401,403,503):
            from linuxdo_guest import NOTICE
            raise ReadError(NOTICE)
        if res.status_code>=300:
            raise ReadError('HTTP '+str(res.status_code)+' · '+('访问受限，请稍后再试' if res.status_code in (403,429) else '来源未返回可读内容'))
        buf=bytearray()
        for chunk in res.iter_bytes():
            buf.extend(chunk)
            if len(buf)>6000000:raise ReadError('响应过大')
        return bytes(buf)
def data(url,**kw):
    if not url.startswith('https://linux.do/'):return json.loads(get(url,**kw))
    import linuxdo_guest as guest
    category=kw.get('category')
    if category and not category[2]():raise InterruptedError()
    try:
        value=guest.read(url,{k:v for k,v in kw.items() if k!='category'})
        if value is None:value=json.loads(get(url,**kw))
        if not isinstance(value,dict) or value.get('errors'):raise ReadError(guest.NOTICE)
        return value
    except guest.GuestUnavailable as exc:raise ReadError(str(exc)) from None
    except ValueError:raise ReadError(guest.NOTICE) from None
def plaintext(raw):
    soup=BeautifulSoup(raw or '','html.parser')
    for el in soup.select('script,style,noscript,form,iframe'):el.decompose()
    for table in soup.find_all('table'):
        lines=[]
        for row in table.find_all('tr'):
            cells=[c.get_text(' ',strip=True) for c in row.find_all(['th','td'])]
            if cells:lines.append(' | '.join(cells))
        table.replace_with('\n'+'\n'.join(lines)+'\n')
    for br in soup.find_all('br'):br.replace_with('\n')
    for block in soup.select('p,li,pre,h1,h2,h3,h4,div'):block.insert_after('\n')
    return re.sub(r'\n[ \t\n]+','\n',soup.get_text()).strip()
def item(site,thread,title,url,body,kind='post',suffix='',ts=None,start=None,author=''):
    if not str(url).startswith('https://'):raise ReadError('无有效出处')
    return dict(source=site,uid=f'{thread}:{kind}:{suffix}',thread=str(thread),parent=str(thread) if suffix else '',
       title=str(title or '')[:210],kind=kind,part=1,url=url,start=start,end=None,published=ts,
       author=str(author or '')[:75],body=str(body or '').strip()[:32000])
def numeric(num):
    if not re.fullmatch(r'[0-9]{1,16}',str(num)):raise ReadError('无效条目')
    return str(num)
def youtube_id(t):
    if not re.fullmatch(r'[a-zA-Z0-9_-]{11}',str(t)):raise ReadError('无效视频编号')
    return t
def yt_url(ref):return 'https://www.youtube.com/watch?v='+youtube_id(ref)
def ydl(query,flat):
    from yt_dlp import YoutubeDL
    class Quiet:
        def debug(self,*a,**k):pass
        info=warning=error=debug
    opts={'logger':Quiet(),'ignoreconfig':True,'skip_download':True,'cachedir':False,'extract_flat':flat,'playlistend':10,
          'socket_timeout':10,'retries':0,'extractor_retries':0,'ignore_no_formats_error':True,'quiet':True,'no_warnings':True}
    if not flat:
        opts.update(getcomments=True,extractor_args={'youtube':{'max_comments':['12','12','0','0','1'],'comment_sort':['top']}})
    with YoutubeDL(opts) as d:return d.extract_info(query,download=False)
def yt_search(q,c):
    key=c.get('youtubeKey')
    if key:
        r=data('https://www.googleapis.com/youtube/v3/search',key=key,part='snippet',q=q,type='video',maxResults=10)
        for x in r.get('items',[]):
            ref=x['id']['videoId'];v=x['snippet']
            yield item('youtube',ref,html.unescape(v['title']),yt_url(ref),v['description'],'snippet',ts=v.get('publishedAt'),author=v.get('channelTitle'))
    else:
        for v in ydl('ytsearch10:'+q,True).get('entries',[]):
            if not v or not re.fullmatch('[a-zA-Z0-9_-]{11}',v.get('id','')):continue
            yield item('youtube',v['id'],v.get('title'),yt_url(v['id']),v.get('description'),'snippet',ts=v.get('timestamp'),author=v.get('channel'))
def yt_read(hit,c,errors,alive):
    ref=hit['thread'];url=yt_url(ref);title=hit['title']
    key=c.get('youtubeKey')
    discussion=[]
    try:
        if key:
            v=data('https://www.googleapis.com/youtube/v3/videos',key=key,part='snippet',id=ref)['items'][0]['snippet']
            author=v.get('channelTitle');ts=v.get('publishedAt')
        else:
            v=ydl(url,False);author=v.get('uploader');ts=v.get('timestamp')
            discussion=v.get('comments') or []
        if v.get('description'):yield item('youtube',ref,title,url,v['description'],'video',ts=ts,author=author)
    except Exception:errors.append('视频详情暂不可读')
    if not alive():return
    try:
        import requests
        from youtube_transcript_api import YouTubeTranscriptApi
        class Timed(requests.Session):
            def request(self,*a,**kw):
                kw['timeout']=10
                return super().request(*a,**kw)
        with Timed() as session:
            options=YouTubeTranscriptApi(http_client=session).list(ref)
            tracks=list(options)
            if not tracks:raise ReadError('未提供字幕')
            chosen=min(tracks,key=lambda x:(0 if x.language_code.startswith('zh') else 1 if x.language_code.startswith('en') else 2,x.is_generated))
            rows=chosen.fetch()
            text=[];start=0
            for s in rows:
                if not alive():return
                if text and (s.start-start>=35 or len(' '.join(text))>=380):
                    yield item('youtube',ref,title,url+'&t='+str(int(start))+'s',' '.join(text),'auto_caption' if chosen.is_generated else 'transcript',str(start),start=start)
                    text=[]
                if not text:start=s.start
                text.append(s.text)
            if text:yield item('youtube',ref,title,url+'&t='+str(int(start))+'s',' '.join(text),'auto_caption' if chosen.is_generated else 'transcript',str(start),start=start)
    except Exception as exc:errors.append('字幕不可用 · '+type(exc).__name__)
    if key and alive():
        try:
            r=data('https://www.googleapis.com/youtube/v3/commentThreads',key=key,part='snippet',videoId=ref,maxResults=25,textFormat='plainText')
            for v in r.get('items',[]):
                com=v['snippet']['topLevelComment'];meta=com['snippet']
                yield item('youtube',ref,title,url+'&lc='+com['id'],meta['textDisplay'],'comment',com['id'],meta.get('publishedAt'))
        except Exception:errors.append('未能读取评论，可能已关闭')
    elif not key and alive():
        received=0
        for x in discussion[:12]:
            cid=x.get('id');body=x.get('text')
            if not body or not isinstance(cid,str) or not re.fullmatch(r'[A-Za-z0-9_-]{3,120}',cid):continue
            # Public comment dates can be rounded ("a year ago"). Leave their exact time unknown.
            yield item('youtube',ref,title,url+'&lc='+cid,body,'comment',cid)
            received+=1
        if not received:errors.append('未读到公开评论，可能已关闭或暂不可用')
def reddit(q,c,ref=None):
    import praw
    if not c.get('client') or not c.get('contact'):
        raise ReadError('需在来源与数据中配置已获准的 Reddit 应用')
    config=dict(client_id=c['client'],client_secret=c.get('secret'),user_agent='windows:shiwen-reader:v1 (by /u/'+c['contact']+')',
       check_for_updates=False,requestor_kwargs={'timeout':12})
    config.update(refresh_token=c.get("refresh"),username=None,password=None)
    api=praw.Reddit(**config)
    try:
        if not ref:
            for s in api.subreddit('all').search(q,limit=12):
                if not s.over_18:
                    yield item('reddit',s.id,s.title,'https://www.reddit.com'+s.permalink,s.selftext[:390],'snippet',ts=int(s.created_utc))
        else:
            if not re.fullmatch(r'[a-z0-9]{1,14}',ref):raise ReadError('无效帖子编号')
            s=api.submission(id=ref);s.comment_sort='top';s.comment_limit=24
            if s.over_18:return
            if s.selftext not in ('[removed]','[deleted]'):
                yield item('reddit',s.id,s.title,'https://www.reddit.com'+s.permalink,s.selftext,'post',ts=int(s.created_utc))
            s.comments.replace_more(limit=0)
            for x in s.comments.list()[:30]:
                if x.body not in ('[removed]','[deleted]'):yield item('reddit',s.id,s.title,'https://www.reddit.com'+x.permalink,x.body,'comment',x.id,int(x.created_utc))
    finally:
        if hasattr(api,'close'):api.close()
def telegram_rows(name,q):
    raw=get('https://t.me/s/'+name,**({'q':q} if q else {}))
    page=BeautifulSoup(raw,'html.parser')
    for msg in page.select('.tgme_widget_message[data-post]')[:40]:
        pid=msg['data-post'].lower()
        if not re.fullmatch(re.escape(name)+r'/[0-9]{1,15}',pid):continue
        text=msg.select_one('.tgme_widget_message_text')
        if not text:continue
        body=plaintext(str(text));t=msg.find('time')
        yield item('telegram',pid,'@'+name+' · '+body[:80],'https://t.me/'+pid,body,'channel',ts=t.get('datetime') if t else None,author=name)
async def tg_public(name,q,c):
    from telethon.tl.types import Channel
    client=accounts.tg_client(c,c['tgSession']);rows=[]
    try:
        await client.connect()
        if not await client.is_user_authorized():raise ReadError('Telegram 登录已失效')
        peer=await client.get_entity('@'+name)
        if not isinstance(peer,Channel) or not peer.broadcast or str(peer.username or '').lower()!=name:
            raise ReadError('只允许读取有公开用户名的广播频道')
        async for message in client.iter_messages(peer,search=q,limit=15):
            if not message.message:continue
            pid=name+'/'+str(message.id)
            rows.append(item('telegram',pid,'@'+name+' · '+message.message[:80],'https://t.me/'+pid,message.message,'channel',ts=int(message.date.timestamp()),author=name))
    finally:await client.disconnect()
    return rows
def telegram(q,c,errors):
    if not c.get('channels'):raise ReadError(NO_ACCOUNT)
    for name in accounts.names(','.join(c['channels'])):
        if '_guard' in c:c['_guard']()
        try:
            if c.get('tgSession'):yield from asyncio.run(asyncio.wait_for(tg_public(name,q,c),20))
            else:yield from telegram_rows(name,q)
        except Exception as exc:errors.append('@'+name+' · '+reason(exc))
_stack_lock=threading.Lock()
_stack_until={}

def stack_data(path,**params):
    """Apply API backoff across both source readers and the independent roam workers."""
    method=re.sub(r'/[0-9]+(?=/|$)','/id',path)
    with _stack_lock:
        wait=_stack_until.get(method,0)-time.monotonic()
        if wait>0:raise ReadError(f'论坛冷却中，请在 {int(wait)+1} 秒后再试')
        result=data('https://api.stackexchange.com/2.3/'+path,site='stackoverflow',filter='withbody',**params)
        if result.get('backoff'):_stack_until[method]=time.monotonic()+int(result['backoff'])
        if not isinstance(result.get('items'),list):raise ReadError('论坛未返回可用内容')
        return result

def topic_data(site,key,floor=None):
    suffix='' if floor is None else '/'+numeric(floor)
    topic=data(forums.link(site,key)+suffix+'.json')
    if str(topic.get('id'))!=str(key) or not forums.public(topic):raise ReadError('论坛原帖不可用')
    return topic

def thread_read(site,hit,errors,alive):
    """Retain the actual search hit and the post it answers, even in long threads."""
    key=numeric(hit['thread'])
    base=forums.link(site,key)
    posts={}
    def window(floor=None):
        if not alive():raise InterruptedError()
        topic=topic_data(site,key,floor)
        for p in topic.get('post_stream',{}).get('posts',[]):
            if not forums.public(p) or p.get('post_type',1)!=1 or str(p.get('topic_id',key))!=key:continue
            n=str(p.get('post_number'))
            if not re.fullmatch(forums.ID,n):continue
            text=plaintext(p.get('cooked'))
            if not text:continue
            row=item(site,key,hit['title'],base+'/'+n,text,'post' if n=='1' else 'comment',n,p.get('created_at'),author=p.get('username',''))
            row['postNumber']=int(n)
            parent=str(p.get('reply_to_post_number'))
            if re.fullmatch(forums.ID,parent) and int(parent)<int(n):row['replyTo']=int(parent)
            posts[n]=row
    target=str(hit.get('postNumber','1'))
    if not re.fullmatch(forums.ID,target):raise ReadError('论坛楼层无效')
    window()
    parent=None
    try:
        if target not in posts and target!='1':window(target)
        if target not in posts and target!='1':errors.append('未取得命中的公开楼层')
        parent=posts.get(target,{}).get('replyTo')
        if parent and str(parent) not in posts:
            window(parent)
            if str(parent) not in posts:errors.append('被回复的楼层不可用')
    except InterruptedError:raise
    except (ReadError,httpx.HTTPError,ValueError) as exc:errors.append(reason(exc))
    order=dict.fromkeys([target,str(parent),'1',*posts])
    selected={n:posts[n] for n in [n for n in order if n in posts][:24]}
    for r in selected.values():
        prior=selected.get(str(r.get('replyTo')))
        if prior:
            from verification import identity
            r['replyKey']=identity(prior)
        yield r

def discover(site,q,c,errors):
    if site=='youtube':yield from yt_search(q,c)
    elif site=='reddit':yield from reddit(q,c)
    elif site=='telegram':yield from telegram(q,c,errors)
    elif site=='stack':
        r=stack_data('search/advanced',q=q,pagesize=12,sort='relevance')
        for x in r.get('items',[]):
            k=numeric(x['question_id'])
            yield item(site,k,html.unescape(x['title']),'https://stackoverflow.com/questions/'+k,plaintext(x.get('body')),'post',ts=x.get('creation_date'))
    elif site=='hackernews':
        for x in data('https://hn.algolia.com/api/v1/search',query=q,tags='story',hitsPerPage=15).get('hits',[]):
            k=numeric(x['objectID']);yield item(site,k,x['title'],'https://news.ycombinator.com/item?id='+k,plaintext(x.get('story_text')),'snippet',ts=x.get('created_at_i'))
    elif site in forums.DISCOURSE:
        result=data(forums.DISCOURSE[site][1]+'/search.json',q=q)
        posts={}
        for p in result.get('posts',[]):
            if forums.public(p):posts.setdefault(str(p.get('topic_id')),p)
        for x in result.get('topics',[])[:14]:
            if not forums.public(x):continue
            k=numeric(x['id'])
            p=posts.get(k,{})
            hit=item(site,k,x['title'],forums.link(site,k),plaintext(p.get('blurb') or x.get('excerpt')),'snippet',ts=p.get('created_at'),author=p.get('username',''))
            if re.fullmatch(forums.ID,str(p.get('post_number'))):
                hit['postNumber']=int(p['post_number'])
                hit['url']+='/'+str(hit['postNumber'])
            yield hit
    elif site=='v2ex':
        import feedparser
        feed=feedparser.parse(get('https://www.v2ex.com/index.xml'))
        for x in feed.entries[:60]:
            m=re.fullmatch(r'https://(?:www\.)?v2ex\.com/t/([0-9]+)(?:#reply[0-9]+)?',x.link)
            if not m:continue
            yield item(site,m[1],x.title,x.link.split('#')[0],plaintext(x.get('summary','')),'post',ts=x.get('published') or x.get('updated'))
def read(site,hit,c,errors,alive):
    ref=hit['thread'];title=hit['title']
    if site=='youtube':yield from yt_read(hit,c,errors,alive)
    elif site=='reddit':yield from reddit('',c,ref)
    elif site=='telegram':
        if ref.split('/')[0] in c.get('channels',[]) and hit['kind']=='channel':yield hit
    elif site=='stack':
        k=numeric(ref)
        if hit['kind']=='post':yield hit
        r=stack_data('questions/'+k+'/answers',sort='votes',pagesize=10)
        for x in r.get('items',[]):
            if str(x.get('question_id'))!=k:continue
            i=numeric(x['answer_id'])
            yield item(site,k,title,'https://stackoverflow.com/a/'+i,plaintext(x.get('body')),'answer',i,x.get('creation_date'),author=(x.get('owner') or {}).get('display_name',''))
    elif site=='hackernews':
        k=numeric(ref);r=data('https://hn.algolia.com/api/v1/items/'+k)
        if r.get('text'):yield item(site,k,title,hit['url'],plaintext(r['text']),'post',ts=r.get('created_at_i'))
        for com in r.get('children',[])[:26]:
            i=numeric(com['id'])
            if com.get('text'):yield item(site,k,title,'https://news.ycombinator.com/item?id='+i,plaintext(com['text']),'comment',i,com.get('created_at_i'))
    elif site in forums.DISCOURSE:
        yield from thread_read(site,hit,errors,alive)
    elif site=='v2ex':
        k=numeric(ref)
        if hit['kind']=='post':yield hit
        for post in data('https://www.v2ex.com/api/replies/show.json',topic_id=k)[:20]:
            i=numeric(post['id']);yield item(site,k,title,hit['url']+'#r_'+i,post.get('content'),'comment',i,post.get('created'))
def reason(exc):
    if isinstance(exc,ReadError):return str(exc)
    if isinstance(exc,httpx.TimeoutException):return '来源超时'
    return '来源读取未完成 · '+type(exc).__name__
def collect(site,q,cfg,alive,note,prior,score,root):
    errors=[];log=list(cfg.get('_lookup',[]));docs=[];opened=0;unique=set();depth=cfg.get('depth',3)
    def record(op,label,n,error='',**extra):
        log.append(dict(site=site,op=op,q=q,read=label,n=n,error=error,ref='',**extra))
    try:
        if not alive():raise InterruptedError()
        try:c,cfg['_accessMode'],stamp=accounts.reader(site)
        except ValueError as ex:raise ReadError(str(ex)) from None
        def ensure():
            if not alive():raise InterruptedError()
            if not accounts.current(site,stamp):raise ReadError('来源身份已变化，请重新检索')
        if stamp:
            if cfg.get('_readerStamp',stamp)!=stamp:raise ReadError('来源身份已变化，请重新检索')
            if site=='reddit' and stamp[2]=='legacy':raise ReadError('请先选择 Reddit 应用配置')
            if any(row.get('accessRevision',stamp[1])!=stamp[1] for row in log):
                raise ReadError('来源身份已变化，请重新检索')
            if site=='telegram':c['_guard']=ensure
        if '_selection' in cfg:hits=cfg['_selection']
        else:
            note(LABEL[site]+' · 搜索公开内容')
            pool=list(discover(site,q,c,errors))
            ensure()
            hits,method=retrieval.shortlist(root,q,pool,prior,score,depth,cfg.get('_focus',''))
            record(site+'-search','搜索',len(pool),'、'.join(errors)[:160],relevant=len(hits),sample=len(pool),method=method)
            ensure()
            if stamp:log[-1]['accessRevision']=stamp[1]
            if hits and cfg.get('_discover'):return dict(candidates=hits,log=log,errors=errors,rows=[])
        for hit in hits[:depth]:
            ensure()
            if hit.get('source')!=site:continue
            note(LABEL[site]+' · '+hit['title'][:60])
            before=len(docs);ec=len(errors)
            try:
                for row in read(site,hit,c,errors,alive):
                    ensure()
                    if row['kind']=='snippet' or not row['body'] or row['uid'] in unique:continue
                    unique.add(row['uid']);docs.append(row)
            except InterruptedError:raise
            except Exception as exc:errors.append(reason(exc))
            record(site+'-detail','正文及讨论',len(docs)-before,'、'.join(errors[ec:])[:170])
            ensure()
            if len(docs)>before:
                opened+=1
                if cfg.get('_partial'):cfg['_partial'](docs[before:])
            if any('429' in err or '冷却' in err for err in errors):break
    except InterruptedError:raise
    except Exception as exc:
        docs.clear();opened=0
        errors.append(reason(exc));record(site+'-search','搜索',0,errors[-1])
    return dict(rows=docs,log=log,errors=errors,opened=opened)

