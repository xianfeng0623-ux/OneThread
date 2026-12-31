"""Bounded, evidence-based valuation of public leads. No topic-specific rules."""
import json
import re
import live_sources as src
from retrieval import clean_preview
from verification import canonical,clean,identity,query,public_search

AXES=('fit','answer','gain','branch','use','trust','time')
WEIGHTS=(25,20,15,15,10,10,5)
GAPS=('meaning','mechanism','conditions','conflict','clear','noise')
REASONS={
    'route':'可能提供一条可验证的新途径',
    'limit':'有助于核对适用条件或排除误解',
    'transfer':'可能把已有方法用于其他问题',
    'mechanism':'有机会解释背后的机制及关联',
    'counter':'有反例或互相冲突的说法需要核实',
    'weak':'现有语境不足以确认具体用途',
    'repeat':'与已有材料重复，新增信息有限',
    'noise':'只有同名、推广或无关的提及',
}
CUT=55

def evaluate(item,world):
    scores=item.get('scores')
    cost=item.get('cost')
    if (not isinstance(scores,list) or len(scores)!=len(AXES)
        or not all(type(s) is int and 0<=s<=5 for s in scores)
        or type(cost) is not int or not 1<=cost<=5
        or item.get('relation') not in ('direct','adjacent','unclear','none')
        or item.get('gap') not in GAPS or not isinstance(item.get('reason'),str)
        or item['reason'] not in REASONS):
        return None
    # A tangent competes on its own merits. Do not penalize it for not answering the seed.
    weighted=sum(v*w for v,w in zip(scores,WEIGHTS))
    total=round(weighted/5)
    independent=round((weighted-scores[1]*WEIGHTS[1])*100/(5*(100-WEIGHTS[1])))
    points=independent if world else total
    return dict(scores=dict(zip(AXES,scores)),total=total,independent=independent,points=points,
                world=world,cost=cost,priority=points-2*(cost-1),gap=item['gap'],
                reason=REASONS[item['reason']],relation=item['relation'])

def priority(b):
    score=b.get('rating')
    if score:return min(100,score['priority']+5*int(bool(b.get('recommended'))))
    return 20*(b.get('value',5)+int(bool(b.get('recommended'))))

def decide(r,can_preview,checked=False,supported=False):
    s=r['scores'];rel=r['relation']
    if r['gap']=='noise' or rel=='none':return 'archive'
    if r.get('features',{}).get('novelty') in ('instance','repeat'):return 'watch'
    if r.get('tier')=='D':return 'archive'
    if r.get('tier') in ('C','X'):return 'watch'
    if r.get('version') in (3,4):
        if checked and not supported:return 'watch'
        if r['cap']<=48:return 'watch'
        if rel=='unclear' or r['gap']!='clear' or r['confidence']<60 or r['points']<CUT:
            if can_preview and not checked and (r['priority']>=35 or r.get('probe',0)>=3):return 'preview'
            if r['confidence']<40 or rel=='unclear' or r['gap']=='meaning':return 'watch'
        return 'deepen' if r['points']>=CUT and rel in ('direct','adjacent') and max(s['fit'],s['answer'])>=2 else 'watch'
    relevant=rel in ('direct','adjacent') and s['fit']>=2
    prospect=max(s['gain'],s['branch'],s['answer'],s['use'])
    # An entity can be under-described without being worthless.
    uncertain=(rel=='unclear' or r['gap']!='clear' or s['trust']<=2 or r['points']<CUT)
    if can_preview and not checked and uncertain and (
            rel=='unclear' or (s['fit']>=1 and prospect>=2)):
        return 'preview'
    if checked and not supported:return 'watch'
    if relevant and r['points']>=CUT:return 'deepen'
    return 'watch'

def term_for(b):
    proposal=b.get('inquiry') or {}
    if proposal.get('query') and b.get('ref',{}).get('quote') and public_search(proposal['query']):
        return proposal['query']
    # Literal fallback when a separate decision has not supplied a public query.
    term=clean(b['label'],43)
    if (not 2<=len(term)<=42 or not query(term) or clean_preview(term)!=term
        or re.search(r'[:/\\@]|密码|验证码|口令|密钥|[0-9]{6,}',term)
        or term.casefold() not in b['ref'].get('quote','').casefold()):return ''
    return term

def terms_for_preview(term):
    # Multi-word searches can match across the headline and passage, in either order.
    return list(dict.fromkeys(k for k in term.lower().split() if len(canonical(k))>=2))

def snippet(row,term,local):
    title=clean_preview(row.get('title'))[:100]
    text=clean_preview(row.get('body'))
    i=text.lower().find(term.lower())
    if i<0 and term.lower() not in title.lower():
        keys=terms_for_preview(term)
        matched=[k for k in keys if k in text.lower() or k in title.lower()]
        if len(matched)<max(2,(len(keys)+1)//2):return
        i=next((text.lower().find(k) for k in matched if k in text.lower()),0)
    url=src.public_url(row.get('url'))
    if not url or not text and not title:return
    start=max(0,i-75)
    return dict(source=row['source'],kind=row['kind'] if local else 'snippet',
                title=title,quote=text[start:start+210] or title,url=url,
                key=identity(row) if local else '',local=local,
                second=row.get('start'),part=row.get('part'),
                thread=str(row.get('thread') or url)[:400])

def add_context(con,jid,selected):
    """A subtitle may end mid-sentence. Keep its exact quotation distinct from nearby lines."""
    for x in selected:
        t=x.get('second')
        if (x['kind'] not in ('transcript','asr','auto_caption') or type(t) not in (float,int) or len(x['quote'])>=65):continue
        rows=con.execute("""select distinct d.body from members m join docs d on d.id=m.doc
            where m.job=? and instr(d.body,?)>0 and json_extract(d.body,'$.start') between ? and ?
            limit 60""",(jid,x['thread'],t-10,t+8))
        nearby=[r for (raw,) in rows if (r:=json.loads(raw)) and r.get('kind')==x['kind']
                and r.get('thread')==x['thread'] and r.get('part')==x.get('part') and r.get('source')==x['source']
                and type(r.get('start')) in (float,int)]
        nearby.sort(key=lambda r:r['start'])
        before=[clean_preview(r['body']) for r in nearby if r['start']<t][-4:]
        after=[clean_preview(r['body']) for r in nearby if r['start']>t][:2]
        if before or after:x.update(before=' '.join(before)[-100:],after=' '.join(after)[:70])

def local_context(engine,jid,term,ref,sites):
    """Search members of the same job only. Limit materialization and diversify threads."""
    groups={};seen={canonical(ref.get('quote',''))}
    with engine.con() as con:
        keys=terms_for_preview(term)
        keys=keys[:6] if len(keys)>1 else [term]
        where=' OR '.join('instr(lower(d.body),lower(?))>0' for _ in keys)
        rows=con.execute(f"""select distinct d.id,d.body from members m join docs d on d.id=m.doc
            where m.job=? and ({where}) and d.id!=? limit 90""",
            (jid,*keys,ref.get('key','')))
        for key,raw in rows:
            row=json.loads(raw)
            if row.get('source') not in sites:continue
            x=snippet(row,term,True)
            if not x or len(x['quote'])<8 or canonical(x['quote']) in seen:continue
            seen.add(canonical(x['quote']))
            groups.setdefault((x['source'],x['thread']),[]).append(x)
    for rows in groups.values():
        rows.sort(key=lambda x:(x['kind'] in ('comment','video'),-len(x['quote'])))
    selected=[rows[n] for n in range(2) for rows in groups.values() if len(rows)>n][:6]
    if selected:
        with engine.con() as con:add_context(con,jid,selected)
    return selected

def sufficient(rows):
    return len({(x['source'],x['thread']) for x in rows if len(x['quote'])>=18})>=2

def payload(rows):
    return [dict(id=i,source=x['source'],kind=x['kind'],title=x['title'],excerpt=x['quote'],
                 before=x.get('before',''),after=x.get('after',''))
            for i,x in enumerate(rows,1)]

def cited(rows,ids):
    if not isinstance(ids,list):return []
    return [rows[i-1] for i in dict.fromkeys(v for v in ids if type(v) is int and 1<=v<=len(rows))][:3]
