"""Separate information gain of the object from the interest of the surrounding passage."""
import re

TIERS={'S':'新路线','A':'关键概念','B':'条件与反例','C':'已知路线的实例','D':'重复或泛称','X':'待补全'}
SUBJECTS=('route','concept','boundary','entity','mention','fragment')
ORDER=dict(S=5,A=4,B=3,C=2,D=1,X=0)

def valid(item):
    return (isinstance(item.get('tier'),str) and item['tier'] in TIERS and
            item.get('subject') in SUBJECTS and isinstance(item.get('test',''),str))

def norm(s):
    return re.sub(r'[\W_]+','',s.casefold())

def attach(b,item,facts,rows=()):
    if not valid(item):return facts
    term=str(b.get('label','')).strip()
    question=' '.join(item.get('test','').split())
    if re.search(r'://|@|[a-zA-Z0-9_-]{32,}|[0-9]{8,}|cookie|bearer|password',question,re.I):question=''
    broken=bool(re.match(r'^(?:了(?!解|结|断|却|然|悟|不起)|的|以及|从而|并且|地将|就把|而且|[，。！？、])',term))
    ref=b.get('newRef') or b.get('ref') or {}
    excerpts=[ref.get('quote','')[:150],*[x.get('excerpt') or x.get('quote','') for x in rows]]
    linked=[t for t in excerpts if norm(term) and norm(term) in norm(t)]
    facts.update(firstTier=item.get('_firstTier'),secondRead=bool(item.get('_secondRead')),mentioned=bool(linked),suggested=item['tier'],subject=item['subject'],test=question[:80],
                 broken=broken,anchored=bool(facts['delta'] and any(facts['delta'] in t for t in linked)))
    return facts

def classify(r,f):
    subject=f['subject'];role=f['role'];new=f['novelty'];s=r['scores']
    tier=f['suggested'];gap=r['gap'];rel=r['relation']
    if f.get('broken') or subject=='fragment' or role=='fragment' or tier=='X':
        return 'X','调查对象不完整，先从原文补全，再重新判断'
    if new=='repeat' or gap=='noise' or rel=='none' or tier=='D':
        return 'D','无关或重复，保留原始出处'
    if subject=='mention' or role=='mention':
        return 'D','仅有名称或泛称，无法把整段材料的价值归给这个词'
    if new=='instance' or tier=='C':
        return 'C','具体实例沿用已有做法，暂未发现改变判断的差异'
    evidence=bool(f.get('delta') and f.get('anchored'))
    if subject=='entity' or role=='example':
        # A named instance needs a direct, decision-changing counterexample to compete.
        if tier=='B' and new in ('counter','condition') and evidence and f.get('test') and rel!='unclear' and s['gain']>=3:
            return 'B','原话指出这个对象改变判断的具体条件或反例'
        return 'C','实体名称本身不产生新路线，保留为实例'
    # An explicit question about a complete concept is a reason to investigate, not evidence it works.
    # Use substantiated mechanism fields when the suggested tier contradicts them.
    mechanism=(new=='mechanism' and role=='mechanism' and gap=='mechanism' and evidence)
    if ((tier=='A' or mechanism) and subject=='concept' and f.get('test') and f.get('mentioned')
            and rel in ('direct','adjacent') and new in ('mechanism','unknown')
            and min(s['gain'],s['branch'],f['probe'])>=3 and max(s['fit'],s['answer'])>=2):
        if mechanism and tier!='A':
            return 'A','原文指向尚待解释的机制，有跨案例价值，未指出已有结论的具体反例'
        return 'A','有明确的待解问题，查清概念有助于理解其他案例'
    if not f.get('test') or rel=='unclear' or gap=='meaning':
        return 'X','还没有可独立核查的问题，需要补足语境'
    if new in ('condition','counter') or subject=='boundary' or tier=='B' or role=='condition':
        if not evidence:return 'X','尚缺能将条件或反例直接归给这个对象的原句'
        return 'B','可核对已有判断的适用条件或反例'
    if not evidence or max(s['fit'],s['answer'])<2:
        return 'X','原句尚不能对应到调查对象及其增量'
    if (tier=='S' and subject=='route' and role in ('path','mechanism') and new=='mechanism'
            and s['gain']>=4 and f['probe']>=3 and rel in ('direct','adjacent')):
        return 'S','可检验不同于已有路线的原理或做法'
    if subject in ('route','concept') and min(s['gain'],s['branch'])>=3 and new=='mechanism':
        return 'A','关键概念可以解释多个问题，值得先查清楚'
    return 'X','尚无法确定新机制或关键概念，等待补证'

def group(b):
    return ORDER.get((b.get('rating') or {}).get('tier'),3)

def can_start(b):
    return bool(b.get('manual') or not b.get('ref') or bool((b.get('director') or {}).get('order')) or group(b)>=3)

def allowed(b):
    return bool(b.get('rnd') or can_start(b))


# Blind second reading for disagreements between semantic type and information gain.
# No candidate names, preferred scores or previous model conclusions in the second input.
REVIEW="""
本批由你独立复核术语的含义，以证据为准，允许维持低分。对每个词先判断它在原句中指唯一的专名、某一类现象或做法、还是无独立含义的残片。尤其注意口语、行业俗称和缩写。一个词能在多个无关案例中描述同一类行为、资源分配方式、风险或成本结构，就可能是机制概念。不能因它在一个已知话题下出现就认定它是该话题的新产品。已知上层路线不意味着已知内部原理。
反过来，品牌、产品、型号要换成同类名称再判断，不应因材料讲了重要机制就给名字提级。空泛描述词与残句仍是 D、X。若指向具体的已知实例，必须能说清它是何种同类对象，不能把未知含义强填成 instance。
若原文给出未解的因果问题，跨场景有解释力，即便是提问或存疑的说法，也应评估弄清它的知识增量、发散价值、可查性。能明确打开不同探索方向才选 S。可解释多个案例且有具体待查问题的概念选 A，subject=concept，gain、branch、probe 各至少 3。区分‘术语有具体指向，原理待解’和‘完全没有指向’。无需以高可信度证明它值得调查。test 提出能区分不同解释、判断边界或风险的具体问题，不输出执行步骤。严格按原先 JSON 格式。
"""

def needs_review(x):
    if not valid(x) or not isinstance(x.get('scores'),list) or len(x['scores'])!=7:return False
    if type(x.get('probe'))!=int or type(x['scores'][2])!=int:return False
    if x['tier'] in ('C','D','X'):
        return (x['probe']>=3 or x['scores'][2]>=2 or x['subject'] in ('concept','route','boundary')
                or x['tier']=='C' and x.get('gap')=='meaning')
    return (x['subject'] in ('entity','mention','fragment') or x.get('novelty') in ('instance','repeat')
            or x['tier']=='B' and x.get('novelty')=='mechanism')

