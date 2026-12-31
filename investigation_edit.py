"""Reader-focused cross-examination, before publication, based only on cited material."""
import re
import datetime as dt
from difflib import SequenceMatcher

PLAN="""把不同当事人的问题摆在一起：谁需要做决定，谁给出承诺，谁承担代价？从原话里挑能揭示差别的材料。能解释一个现象，比列全新闻更重要。优先选择能用一件具体事实检验常见判断的问题。"""
NOTES="""按 inquiry 里的几个不同视角检查原话。你要把零散情况整理成一个可以证伪的判断。找到最有分量的事实，交代发言者、实际处境、前提。比较不同做法时说明到底改了哪一项条件。用最强反例检验判断，异议不准省略。别把提问写成结论。原返回对象另加 lens（最值得追问的问题）、test（什么具体观察能改变判断）、dissent（反证或仍缺的证据），没有原文支撑留空，各限 70 字。"""
WRITE="""按调查文章的标准完成短稿。标题保留改变结论的样本、适用范围或期限。导语直接点明条件和代价；有多项必要条件，概括成最短可核对的步骤。不同条件各引对应原句。每个价格标明出处身份和有效期，未知就明说。读者读完能用自己的话说出具体问题、根本区别、影响哪一步和怎样查证。先从事实中找出最能说明问题的一个矛盾，再按实际情况分层。选一个能被原话核对的现场细节，让读者先看到人、事情和条件。比较时统一对象、时间、代价和尺度，解释不同处境下结论为何改变。材料只有一面，就在那一面之内说清事实，不替另一面猜。对立材料须写清到底是哪句话不成立。收束时给出可观察的检验办法或能改变判断的关键条件，建议要明确标作建议。只要原话能支撑，宁可写清一件小事。不要装作亲历，不要模仿特定作者的腔调，不讲口号。文章结构随事实展开，不显示流程标签。标题、导语、每段各有作用，后一段要带来新事实或新解释。材料不足以说清一件事就退稿。写作日 asOf，day 仅指收录日。"""
REVIEW="""独立站到持不同意见的当事人一边审稿。标题和开头的判断究竟有哪句原话能托住？若把最关键的条件改掉，结论是否还成立？材料里的反证、时限、改口、不同主体是否都得到交代？全文是否至少有一个有用区别、一项具体依据和一个读者可核实的判断？只堆名词、连报数字、同一判断改写几遍、把营销当结论、把旧计划当现状都要退稿，具体指出应补或删哪句话。保留原 JSON 契约。"""


def inquiry(sources):
    types={q.get('kind','') for src in sources for q in src.get('quotes',[])}
    challenge=any(q.get('side')=='against' for src in sources for q in src.get('quotes',[]))
    return dict(reader='手头究竟要做哪个判断，哪一项条件足以改变它？',
                witness='具体是谁在什么情况下观察到什么？' if not types.intersection({'评论','comment'}) else '哪些只是评论者的个人经历或问题？',
                skeptic='逐条回应反面材料，指出冲突的准确位置。' if challenge else '还可能有什么解释，现有材料能排除哪一种？',
                origins=len({s.get('origin') for s in sources}))


def problems(story,rows,today=None):
    today=today or dt.date.today()
    paragraphs=[p['text'] for p in story['paragraphs']]
    text='\n'.join([story['title'],story['text'],*paragraphs])
    if re.search(r'\bid\s*#?\d+\b|(?:article|comment|thread):\d+|独立.{0,4}(?:true|false)|(?:材料|资料|来源)\s*#?\d+\b',text,re.I):
        return '去掉内部编号和程序判定词，直接写谁说了什么以及尚缺的出处。'
    for y,m,d in re.findall(r'(?:将于|拟于|预计于)\s*(20\d\d)[年./-](\d{1,2})[月./-](\d{1,2})',text):
        try:date=dt.date(int(y),int(m),int(d))
        except ValueError:return '核对事件日期。'
        if date<today:return '所写日期已经过去。把当时的计划和已证实的执行结果分开。'
    for i,p in enumerate(paragraphs):
        if any(re.sub(r'\W','',p)==re.sub(r'\W','',q) or SequenceMatcher(None,p,q).ratio()>.95 for q in paragraphs[:i]):
            return '两个段落几乎相同。保留有事实的一段，另一段请说明前提或反例。'
    if any(q.get('side')=='against' for row in rows if row['key'] in story['refs'] for q in row.get('quotes',[])):
        if not re.search(r'反|却|另|不同|矛盾|分歧|改口|更正|但|并非|无法|并不|未必|争议|不一|否认|也有',text):
            return '请写明反面材料质疑了哪个判断，不能只取支持原结论的一方。'
    return ''
