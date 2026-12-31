"""One durable checkpoint after each source, then a separate claim audit."""
from pathlib import Path
import time,threading,sqlite3,contextlib,re,json,uuid
import live_sources as src
import retrieval
import model_bridge as model
from verification import now,clean,fp,pack,canonical,query,identity,sample

def number(v,l,h):
    if type(v)!=int or not l<=v<=h:raise ValueError('数值超出范围')
    return v
def choices(cfg):
    sites=list(dict.fromkeys(v for v in cfg.get('sites',src.DEFAULT) if v in src.DOMESTIC+src.ABROAD))
    if not sites:raise ValueError('至少启用一个来源')
    group=clean(cfg.get('group'),20)
    if group and not re.fullmatch(r'\d{5,14}',group):raise ValueError('群号格式不正确')
    return dict(sites=sites,bar=clean(cfg.get('bar'),22) or '人工智能',
        forum=cfg.get('forum') if cfg.get('forum') in src.FORUMS else src.FORUMS[0],
        depth=number(cfg.get('depth',3),1,6),parts=number(cfg.get('parts',2),1,1000),asr=cfg.get('asr') is True,ocr=cfg.get('ocr') is True,
        limit=number(cfg.get('limit',500),1,100000),studyReserve=number(cfg.get('studyReserve',0),0,100),
        newShare=number(cfg.get('newShare',60),0,100),decisionWindow=number(cfg.get('decisionWindow',5),3,20),
        decisionThreshold=number(cfg.get("decisionThreshold",50),1,150),decisionCalls=number(cfg.get("decisionCalls",6),1,24),
        studySlots=number(cfg.get('studySlots',2),1,2),ai=cfg.get('ai') is True,
        group=group,interval=number(cfg.get('interval',240),10,10080),searches=number(cfg.get('searches',50),1,300))

class Engine:
    def __init__(self,root=None,host_alive=lambda:True):
        import install_layout
        self.root=Path(root or install_layout.DATA/'investigation')
        self.root.mkdir(parents=True,exist_ok=True)
        self.db=self.root/'research.sqlite'
        self.reader=src.Collector(self.root/'temp')
        self.host_alive=host_alive;self.lock=threading.RLock()
        self.exit=threading.Event();self.wake=threading.Event();self.busy='';self.runner=None
        with self.con() as c:
            c.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY,body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS members(job TEXT,round INTEGER,doc TEXT,PRIMARY KEY(job,round,doc));
            CREATE TABLE IF NOT EXISTS acquisitions(job TEXT,round INTEGER,doc TEXT,acquired INTEGER NOT NULL,PRIMARY KEY(job,round,doc));
            """)
            self.recover_checkpoint(c)
            self.jobs={k:json.loads(b) for k,b in c.execute('select id,body from jobs')}
            self.prefs=json.loads((c.execute("select v from settings where k='config'").fetchone() or ['{}'])[0])
        from platform_log import Journal
        self.reader.journal=Journal(self.db)
        for j in self.jobs.values():
            if j['status']=='running':j['status']='queued'
    @staticmethod
    def recover_checkpoint(c):
        """Apply staged research on startup only if the original paused job is unchanged."""
        item=c.execute("select v from settings where k='checkpoint-v1'").fetchone()
        if not item:return
        c.execute('begin immediate')
        try:
            pending=json.loads(item[0])
            jid=pending['id']
            row=c.execute('select body from jobs where id=?',(jid,)).fetchone()
            if not row:return
            saved=json.loads(row[0]);updated=pending['job']
            if (fp(saved)!=pending['base'] or saved['status']!='paused' or updated['id']!=jid
                    or updated['topic']!=saved['topic'] or updated['round']<=saved['round']):return
            if c.execute('select 1 from members where job=? and round>? limit 1',(jid,saved['round'])).fetchone():return
            if any(not saved['round']<n<=updated['round'] for n,_ in pending['links']):return
            if any(identity(r)!=k for k,r in pending['docs'].items()):return
            if any(k not in pending['docs'] for _,k in pending['links']):return
        except (ValueError,TypeError,KeyError,AttributeError):
            return
        c.executemany('insert or ignore into docs values (?,?)',((k,pack(r)) for k,r in pending['docs'].items()))
        c.executemany('insert into members values (?,?,?)',((jid,n,k) for n,k in pending['links']))
        c.execute('update jobs set body=? where id=?',(pack(updated),jid))
        c.execute("delete from settings where k='checkpoint-v1'")
    @contextlib.contextmanager
    def con(self):
        with contextlib.closing(sqlite3.connect(self.db,timeout=18)) as c:
            with c:yield c
    def save(self,j):
        # A worker finishing after removal must never resurrect its task.
        if self.jobs.get(j['id']) is not j:return
        j['rev']=time.time_ns()//1000
        with self.con() as c:c.execute("insert or replace into jobs values (?,?)",(j['id'],pack(j)))
    def profile(self):
        with self.con() as c:c.execute("insert or replace into settings values ('config',?)",(pack(self.prefs),))
    def store(self,j,rows):
        acquired=now()
        with self.con() as c:
            for r in rows:
                k=identity(r)
                c.execute("insert or ignore into docs values (?,?)",(k,pack(r)))
                c.execute("insert or ignore into members values (?,?,?)",(j['id'],j['round'],k))
                c.execute("insert or replace into acquisitions values (?,?,?,?)",(j['id'],j['round'],k,acquired))
    def rows(self,j):
        # A document can be acquired again in many rounds. Preserve each round's receipt.
        with self.con() as c:
            rows=c.execute("""select d.body,a.acquired from members m join docs d on d.id=m.doc
                left join acquisitions a on a.job=m.job and a.round=m.round and a.doc=m.doc
                where m.job=? and m.round=? order by m.rowid""",(j['id'],j['round']))
            return [dict(json.loads(body),acquired=at) if at else json.loads(body) for body,at in rows]
    def doc(self,id):
        with self.con() as c:
            v=c.execute('select body from docs where id=?',(id,)).fetchone()
            if not v:raise ValueError('未找到对应材料')
            return json.loads(v[0])
    def log(self,j,n):
        j['history'].append(dict(at=now(),note=clean(n,360)));j['history']=j['history'][-300:]
    def enabled(self,j):
        return not self.exit.is_set() and self.host_alive() and j['status'] in ('queued','running') and self.jobs.get(j['id']) is j
    def new(self,id,topic,cfg,track=False,focus='',parent='root',auto=False,*,publish=True):
        if not re.fullmatch(r'[a-zA-Z0-9_-]{2,80}',id) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',parent):raise ValueError('课题编号无效')
        if not query(topic):raise ValueError('请用可公开检索的关键词，去掉私人信息、链接和账号')
        old=self.jobs.get(id)
        if old and old['status'] in ('queued','running'):return old
        j=old or dict(id=id,studyInstance=uuid.uuid4().hex,round=0,findings=[],history=[],reads=[],routes=[],seen=[],auto=auto)
        j.update(topic=clean(topic),focus=clean(focus),parent=parent,cfg=cfg,status='queued',phase='plan',queue=[],asked=[],cursor=0,
            hint='准备选路',quiet=0,spent=0,attempts=0,delay=0,missed=[],private=[],count=0,track=bool(track),private_checked=False)
        self.log(j,'研究 · '+j['topic'])
        if publish:self.jobs[id]=j;self.save(j);self.wake.set()
        return j
    def record(self,j,b,f):
        if not f['name'] or not f['statement']:return False
        f['route']=b['id'];f['id']='f'+fp(j['id'],canonical(f['name']),canonical(f['statement']))
        old=next((r for r in j['findings'] if r['id']==f['id']),None)
        import knowledge_life
        if old:
            reason=knowledge_life.absorb(j,old,f,b['id'])
            if reason:self.log(j,reason+' · '+f['name'])
            return False
        if not f.get('raw'):knowledge_life.init(f)
        j['findings'].append(f);return True
    def corroborate(self,j,claims,index):
        """Retrieve comparable passages across other reads, including sibling branches."""
        if not claims:return
        sites=set(j['cfg']['sites'])
        with self.con() as c:
            rows=[json.loads(row[0]) for row in c.execute(
                'select d.body from docs d join (select distinct doc from members where job=? order by rowid desc limit 18000) m on d.id=m.doc',
                (j['id'],))]
        rows=[r for r in rows if r['source'] in sites and r['kind'] not in ('snippet','answer_summary','video')]
        used={x['key'] for x in index.values()}
        # Explore a bounded, varied set of other threads, including synonyms with no literal match.
        context=[];counts={}
        for r in rows:
            k=(r['source'],r['thread'])
            if counts.get(k,0)>=2 or identity(r) in used:continue
            counts[k]=counts.get(k,0)+1
            context.append(r)
            if len(context)>=72:break
        for claim in claims:
            title=claim['name']
            keys=src.words(title)|src.words(claim['statement'])
            first=src.words(title)
            if not keys:continue
            matches=[]
            for r in rows:
                body=r['body'].lower()
                tokens=sum(1 for t in keys if t in body)
                if tokens<3 or not any(t in body for t in first):continue
                if identity(r) in used:continue
                matches.append((tokens,r))
            focus=title+' '+claim['statement']
            pool=[];seen_keys=set()
            for r in [x[1] for x in sorted(matches,key=lambda t:-t[0])[:36]]+context:
                key=identity(r)
                if key in used or key in seen_keys:continue
                pool.append(r);seen_keys.add(key)
            sims=retrieval.vector_scores(self.root,focus,pool)
            lex={identity(r):points for points,r in matches}
            peak=max(lex.values(),default=1)
            def rank(i):
                return .55*lex.get(identity(pool[i]),0)/peak+.45*sims.get(i,0)
            best={}
            for i in sorted(range(len(pool)),key=rank,reverse=True):
                r=pool[i]
                k=(r['source'],r['thread'])
                if k in best:continue
                strong=sims.get(i,0)>=.55
                if not strong and identity(r) not in lex:continue
                top=sample([r],focus,2)
                if not top:continue
                piece=max(top,key=lambda v:sum(t in v['text'].lower() for t in keys))
                if not strong and sum(t in piece['text'].lower() for t in keys)<3:continue
                best[k]=piece
                if len(best)>=9:break
            seen=set()
            for piece in best.values():
                if piece['source'] in seen:continue
                seen.add(piece['source'])
                used.add(piece['key']);index[str(len(index)+1)]=piece
                if len(seen)>=3:break


