"""Read-only public discovery. Never accept a URL from a model, UI or forum response."""
import re
from html import unescape

import open_readers as readers
import public_forums as forums
from verification import clean,fp


def stack_list(key,valid):
    path,order='questions','hot'
    if key:
        if key.startswith('answer:'):
            answers=readers.stack_data('answers/'+key[7:])['items']
            key=next((str(a['question_id']) for a in answers if str(a['answer_id'])==key[7:]),'')
            if not re.fullmatch(forums.ID,key):raise readers.ReadError('找不到回答对应的问题')
            if not valid():raise InterruptedError()
        else:key=key[6:]
        path,order='questions/'+key+'/related','rank'
    for row in readers.stack_data(path,sort=order,pagesize=20)['items'][:20]:
        num=str(row.get('question_id',''))
        if num==key:continue
        yield num,row.get('title'),row.get('body'),(row.get('owner') or {}).get('display_name'),row.get('creation_date')


def topics(site,key,valid):
    base=forums.DISCOURSE[site][1]
    category=None
    if key:
        key=key.split(':')[1]
        category=str(readers.topic_data(site,key).get('category_id',''))
        if not re.fullmatch(forums.ID,category):raise readers.ReadError('找不到原帖板块')
        if not valid():raise InterruptedError()
        payload=readers.data(base+'/c/'+category+'.json',category=(base,category,valid))
    else:payload=readers.data(base+'/latest.json')
    users={u['id']:u.get('username') for u in payload.get('users',[]) if 'id' in u}
    for row in payload['topic_list']['topics'][:30]:
        if not forums.public(row):continue
        num=str(row.get('id',''))
        if num==key or category and str(row.get('category_id'))!=category:continue
        posters=row.get('posters') or []
        author=users.get(posters[0].get('user_id')) if posters else ''
        yield num,row.get('title'),row.get('excerpt'),author,row.get('created_at')


def feed(site,key,valid):
    prefix='(?:stack|answer)' if site=='stack' else re.escape(site)
    if key and not re.fullmatch(prefix+':'+forums.ID,key):raise ValueError('原帖编号无效')
    if not valid():raise InterruptedError()
    rows=stack_list(key,valid) if site=='stack' else topics(site,key,valid)
    result={}
    for num,title,raw,author,at in rows:
        if not re.fullmatch(forums.ID,num) or not clean(title):continue
        url=forums.link(site,num)
        result[url]=dict(id=fp('feed',url),source=forums.LABEL[site],title=clean(unescape(title),180),
                         quote=clean(readers.plaintext(raw),600),author=clean(unescape(author or ''),70),
                         published=at,url=url,node='',bv='',fromBV='')
    return list(result.values())


def evidence(site,event):
    key=forums.follow_key(site,event)
    if not key or not key.startswith(site+':'):raise ValueError('无效的论坛出处')
    hit=dict(thread=key.split(':')[1],title=event['title'],kind='snippet')
    passages=[]
    for row in readers.read(site,hit,{},[],lambda:True):
        text=clean(row['body'],480)
        if not text:continue
        passages.append(dict(kind={'post':'正文','comment':'楼层','answer':'回答'}[row['kind']],
                             ref=row['uid'].split(':')[-1],text=text,url=row['url'],
                             author=row['author'],published=row['published']))
        if len(passages)>=9:break
    return passages
