"""Distinguish substantive evidence from the expected benefit of *checking* a clue."""
import re
import json
from collections import defaultdict
from verification import canonical
from retrieval import clean_preview
from lead_value import REASONS, term_for

import discovery
VERSION=2
ROLES={'path':'具体途径','mechanism':'机制','condition':'条件或反例','example':'具体实例',
       'mention':'仅被列举','fragment':'残缺短语','unknown':'待辨别'}
import lead_assessment as assessment
from live_sources import DOMESTIC,ABROAD
PUBLIC=set(DOMESTIC+ABROAD)


def local_signals(engine,jid,leads,sites):
    """One bounded pass per batch, before scoring. No external requests or private sources."""
    candidates=defaultdict(list)
    for b in leads:
        ref=b.get('newRef') or b.get('ref') or {}
        if not ref or ref.get('source') not in sites or b.get('bridge'):continue
        term=term_for(dict(label=b['label'],ref=ref))
        if term:candidates[term.casefold()].append((b['id'],ref))
    if not candidates:return {}
    # Match overlapping terms and count at most one passage per source thread.
    by_start=defaultdict(list)
    for term in candidates:by_start[term[:2]].append(term)
    found=defaultdict(list);seen=defaultdict(set);quotes=defaultdict(set)
    with engine.con() as con:
        rows=con.execute("""select d.id,d.body from members m not indexed join docs d on d.id=m.doc
           where m.job=? order by m.rowid desc limit 40000""",(jid,))
        for key,raw in rows:
            doc=json.loads(raw);site=doc.get('source')
            if site not in sites or site not in PUBLIC:continue
            text=doc.get('body') or ''
            hay=text.casefold()
            if len(candidates)<20:
                matches=[t for t in candidates if t in hay]
            else:
                starts={hay[i:i+2] for i in range(len(hay)-1)}
                matches=[t for k in starts.intersection(by_start) for t in by_start[k] if t in hay]
            if not matches:continue
            thread=doc.get('thread') or doc.get('url')
            if not thread:continue
            for term in matches:
                i=hay.find(term)
                if term.isascii() and ((i and hay[i-1].isascii() and hay[i-1].isalnum()) or
                   (i+len(term)<len(hay) and hay[i+len(term)].isascii() and hay[i+len(term)].isalnum())):continue
                for bid,ref in candidates[term]:
                    if key==ref.get('key') or len(found[bid])>=3 or (site,thread) in seen[bid]:continue
                    excerpt=clean_preview(text[max(0,i-62):i+len(term)+76])
                    mark=canonical(excerpt)
                    if len(mark)<8 or mark in quotes[bid] or mark==canonical(ref.get('quote','')):continue
                    quotes[bid].add(mark);seen[bid].add((site,thread))
                    found[bid].append(dict(source=site,kind=doc.get('kind'),excerpt=excerpt))
    return dict(found)


def nature(term,quote):
    if re.match(r'^(?:的|了的|是一个|以及|and\s|the\s+other\b)',term,re.I):return 'fragment'
    if re.fullmatch(r'(?:该|这个|那个|一种|一个|一款|这些|那些|某个|这类|那类|其他|上述|某些)[\u4e00-\u9fff]{1,5}',term):return 'fragment'
    if term.startswith('--') and len(re.sub(r'&(?:#\d+|\w+);|[\W_\da-zA-Z]','',quote))<5:return 'mention'
    # Generic enumeration, irrespective of language, product type or length of the name.
    sentences=re.split(r'[。！？!?\n；;]',quote)
    for line in sentences:
        if term.casefold() not in line.casefold():continue
        pieces=re.split(r'[,，、|／/]',line)
        if len(pieces)<3:continue
        for i,part in enumerate(pieces):
            if term.casefold() not in part.casefold():continue
            rest=part.casefold().replace(term.casefold(),'').strip()
            if len(rest)<=4 or re.fullmatch(r'(?:等|及|and\s).{0,13}',rest):
                return 'mention'
    return 'unknown'


def routes(j):
    """Use published route scopes, not private preferences, custom cards or the draft."""
    names=set()
    result=[]
    for g in (j.get('outline') or {}).get('groups',[]):
        name=clean_preview(g.get('name',''))[:60]
        if not name or canonical(name) in names:continue
        names.add(canonical(name))
        examples=[clean_preview(v)[:42] for v in (g.get('sections') or {}).values() if isinstance(v,str)]
        result.append(dict(name=name,scope=clean_preview(g.get('scope',''))[:110],examples=examples[:4]))
    for g in j.get('priorMethods',[]):
        if canonical(g['name']) not in names:
            names.add(canonical(g['name']))
            result.append(dict(name=g['name'],scope=g['scope'],examples=g['examples'],prior=True))
    return result[:20]


def catalog(j,jobs=()):
    known=routes(j)
    if not known:
        # Before the first outline, use public, relevant observations as a provisional baseline.
        seen=set()
        sites=PUBLIC.intersection(j['cfg']['sites'])
        for f in reversed(j['findings']):
            if (f.get('raw') or f.get('relevance')!='direct' or not f.get('support')
                or any(x.get('source') not in sites for x in f['support'])):continue
            name=clean_preview(f.get('name',''))[:60]
            if not name or name in seen:continue
            seen.add(name)
            known.append(dict(name=name,scope=clean_preview(f['statement'])[:110],observation=True))
            if len(known)>=8:break
    if j.get('auto'):
        # The global explorer can also recognize published methods from the shared public library.
        seen={canonical(g['name']) for g in known}
        for other in sorted(jobs,key=lambda x:-x.get('rev',0)):
            if other is j or not other.get('outline') or not set(other['cfg']['sites']).issubset(j['cfg']['sites']):continue
            for g in routes(other):
                if g.get('prior') or canonical(g['name']) in seen:continue
                known.append(dict(g,prior=True))
                seen.add(canonical(g['name']))
                if len(known)>=20:break
            if len(known)>=20:break
    return [dict(g,id='m'+str(i)) for i,g in enumerate(known[:20],1)]


NOVELTY={'instance':'已知办法的新实例','repeat':'已知内容重复','mechanism':'不同的办法或机制',
         'condition':'关键条件变化','counter':'原有判断的反例','unknown':'增量待核实'}


def comparison(b,item,rows,methods):
    """Only accept a reference to a method we actually sent. A claimed difference needs text."""
    target=next((g for g in methods if g['id']==item.get('methodId')),None)
    novelty=item.get('novelty')
    missing=not isinstance(novelty,str) or novelty not in NOVELTY
    if missing:novelty='unknown'
    ref=b.get('newRef') or b.get('ref') or {}
    excerpts=[clean_preview(ref.get('quote',''))[:150],*[x.get('excerpt') or x.get('quote','') for x in rows]]
    change=item.get('changeQuote')
    proof=(isinstance(change,str) and 6<=len(change.strip())<=110
           and any(change.strip() in text for text in excerpts)
           and canonical(change)!=canonical(b['label']))
    if novelty in ('mechanism','condition','counter') and not proof:novelty='unknown'
    if novelty in ('repeat','instance') and not target:novelty='unknown'
    if target and novelty=='unknown' and item.get('role')=='example':novelty='instance'
    return dict(novelty=novelty,missing=missing,method=target['name'] if target else '',
                compared=any(not m.get('observation') for m in methods),
                delta=change.strip() if proof and novelty in ('mechanism','condition','counter') else '')


def signals(b,item,rows,methods=()):
    ref=b.get('newRef') or b.get('ref') or {}
    quote=ref.get('quote','')
    shape=nature(b['label'],quote)
    role=item.get('role')
    if not isinstance(role,str) or role not in ROLES:role='unknown'
    if shape=='fragment' or shape=='mention' and role not in ('path','condition','mechanism'):
        role=shape
    probe=item.get('probe')
    if type(probe)!=int or not 0<=probe<=5:probe=None
    evidence=item.get('evidence')
    if not isinstance(evidence,str) or evidence not in assessment.EVIDENCE or probe is None:evidence=None
    return discovery.attach(b,item,dict(**comparison(b,item,rows,methods),role=role,probe=probe,evidence=evidence,threads=min(3,len(rows)),depth=min(3,b.get('depth',0)),
                question=bool(re.search('[?？]',quote)),listed=shape=='mention'),rows)


def calibrate(r,facts,preview):
    """Compute evidence value first. Only the preview scheduler can use the larger opportunity."""
    if facts.get('evidence'):return assessment.score(r,facts,preview,ROLES,NOVELTY)
    base=r['independent'] if r['world'] else r['total']
    s=r['scores'];role=facts['role'];probe=facts.get('probe')
    weak=r['reason']==REASONS['weak']
    unknown=r['gap']=='meaning' or r['relation']=='unclear'
    cap=100;notes=[]
    if role=='fragment':
        cap=18;notes.append('短语不完整')
    elif role=='mention' or facts.get('listed') and preview:
        cap=38;notes.append('原话主要在列举名称')
    elif r['reason']==REASONS['repeat']:
        cap=42;notes.append('与已知内容重复')
    elif weak or r['relation']=='unclear' or unknown and not facts.get('checked'):
        cap=50;notes.append('具体用途仍缺证据')
    elif role=='example' and (s['gain']<=2 or probe is not None and probe<=2):
        cap=48;notes.append('相近实例，增量有限')
    if r['gap']=='noise' or r['relation']=='none':cap=min(cap,15)
    novelty=facts.get('novelty','unknown')
    method=facts.get('method','')
    if novelty in ('instance','repeat'):
        cap=min(cap,24 if novelty=='instance' else 12)
        notes.append('已有相同办法，保留出处，等待不同证据')
    elif facts.get('delta') and role not in ('fragment','mention') and cap>15:
        notes.append('原文有可核对的差异')
    elif facts.get('compared') and (facts.get('missing') or method or role in ('example','path','mechanism','condition')):
        cap=min(cap,48)
        notes.append('尚缺能说明不同做法的原话')
    points=min(base,cap)
    # Give a question with context a fair look without raising its factual confidence.
    threads=facts['threads']
    if threads:notes.append('另有 '+str(threads)+' 个页面可比对')
    benefit=probe if probe is not None else max(s['branch'],s['gain'])
    potential=12+benefit*5+min(3,s['fit'])*3+min(3,s['branch'])*2
    if unknown:potential+=10
    if role in ('mechanism','condition','path'):potential+=7
    if facts['depth']>=2:potential+=5
    if facts['question']:potential+=5
    potential+=threads*7
    if role=='fragment' or cap in (42,48) or role=='mention' or facts.get('listed') or cap==15:
        potential=min(potential,cap)
    if not threads and unknown and s['fit']<=1:potential=min(potential,44)
    if not threads and weak:potential=min(potential,50)
    if probe is not None and probe<=1:potential=min(potential,38)
    distinct=bool(facts.get('delta')) and role not in ('fragment','mention') and cap>=50 and s['fit']>=2
    if distinct:potential=max(72,potential+10)
    if novelty in ('instance','repeat'):potential=points
    opportunity=max(points,min(82,potential)) if preview else points
    bonus=8 if distinct and not preview else 0
    if opportunity>points:notes.append('先补查，不能据此认定结论')
    r.update(version=VERSION,features=facts,role=ROLES[role],points=points,opportunity=opportunity,
             priority=min(100,opportunity+bonus)-2*(r['cost']-1),notes=notes,provisional=preview,
             novelty=NOVELTY[novelty],methodName=method,delta=facts.get('delta',''),bonus=min(100-opportunity,bonus))
    return r


def refresh_queue(engine,j):
    work=[b for b in j['front'] if b.get('rating') and b['rating'].get('version') not in (VERSION,3,4)
          and b.get('ref') and not b.get('manual') and not b.get('bridge') and not b.get('rnd')
          and b['status'] in ('ready','waiting') and b['stage'] in ('preview','search')]
    if not work:return
    local=local_signals(engine,j['id'],work,j['cfg']['sites'])
    for b in work:
        r=b['rating']
        facts=signals(b,{},local.get(b['id'],[]))
        if j.get('priorMethods') or (j.get('outline') or {}).get('groups'):facts['pendingComparison']=True
        calibrate(r,facts,b['stage']=='preview')
        b['value']=max(1,(r['points']+10)//20)
    j['rev']+=1
