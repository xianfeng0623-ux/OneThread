"""One receipt per platform action. Persist only bounded labels, times and counts."""
from contextlib import closing
import re
import sqlite3
import time
import public_forums

SITES={'bilibili','zhihu','tieba','forum','github','reddit','youtube','telegram',*public_forums.LABEL,'v2ex','hackernews','web','qq'}
KINDS={'单次检索','查找候选','定向阅读','寻迹','巡游推荐','账号首页','相关推荐','同一投稿人','同一板块','相关问题','立题预查','授权群检索','线索预查'}
MODES={'公开','个人采集器','授权群','应用凭据','登录会话','网页检索服务','未确认','个人应用','独立应用','个人会话','独立会话','原环境配置'}

def state(error,n,until,interrupted=False):
    if interrupted:return '已中断'
    if re.search('授权不足|未授权|未开启|请先|需在|未设置|没有.*权限',error):return '缺少授权或配置'
    if re.search('401|登录|LOGIN|AUTH|sessionrevoked',error,re.I):return '登录或凭据异常'
    if re.search('429|冷却|限流|TooManyRequests|FloodWait|暂缓|LIMIT',error,re.I):return '限流或冷却'
    if re.search('403|FORBIDDEN|RISK|BLOCK|受限',error,re.I):return '访问受限'
    if re.search('TIMEOUT|超时|连接|NETWORK',error,re.I):return '网络异常'
    if error:return '部分取得' if n else '未完成'
    if until>time.time():return '已进入冷却'
    return '已取得' if n else '无结果'

class Journal:
    def __init__(self,path):
        self.path=path
        self.fault=False
        with closing(sqlite3.connect(path)) as c,c:
            c.execute("""CREATE TABLE IF NOT EXISTS platform_log(
                at INTEGER,site TEXT,action TEXT,mode TEXT,status TEXT,n INTEGER,until_at INTEGER)""")
            c.execute('CREATE INDEX IF NOT EXISTS access_at ON platform_log(at)')

    def record(self,site,action,mode,n=0,errors=(),until=0,interrupted=False):
        if site not in SITES or action not in KINDS:return
        if mode not in MODES:mode='未确认'
        try:
            text=' '.join(str(x)[:250] for x in errors)
            status=state(text,n,until,interrupted)
            at=int(time.time())
            with closing(sqlite3.connect(self.path,timeout=2)) as c,c:
                c.execute('INSERT INTO platform_log VALUES(?,?,?,?,?,?,?)',
                          (at,site,action,mode,status,int(n),int(until) if until>at else 0))
                c.execute('DELETE FROM platform_log WHERE at<?',(at-90*86400,))
        except (ValueError,TypeError,sqlite3.Error):
            self.fault=True

    def coverage(self,since):
        """Count research attempts, without exposing queries, raw errors or group activity."""
        if type(since)!=int or not 0<=since<=32503680000:raise ValueError('无效的动态起始时间')
        with closing(sqlite3.connect(self.path)) as c:
            rows=c.execute("""SELECT site,status,count(*),max(at) FROM platform_log
                WHERE at>=? AND site!='qq' AND action NOT IN ('单次检索','授权群检索')
                GROUP BY site,status ORDER BY max(at) DESC""",(since,)).fetchall()
        success=0
        failure=0
        last=None
        for site,status,n,at in rows:
            if status in ('已取得','无结果','部分取得'):success+=n
            if status not in ('已取得','无结果'):
                failure+=n
                if last is None:last=dict(site=site,status=status,at=at)
        return dict(success=success,failed=failure,last=last,fault=self.fault,
                    limited=since<int(time.time())-90*86400)

    def view(self,offset=0):
        if type(offset)!=int or not 0<=offset<=10000000:raise ValueError('无效的访问记录页')
        start=int(time.mktime(time.localtime()[:3]+(0,0,0,0,0,-1)))
        with closing(sqlite3.connect(self.path)) as c:
            rows=c.execute('SELECT * FROM platform_log ORDER BY at DESC,rowid DESC LIMIT 61 OFFSET ?',(offset,)).fetchall()
            counts=c.execute('SELECT site,count(*),sum(n) FROM platform_log WHERE at>=? GROUP BY site ORDER BY count(*) DESC',(start,)).fetchall()
        return dict(fault=self.fault,offset=offset,more=len(rows)>60,today=counts,
                    rows=[dict(zip(('at','site','action','mode','status','n','until'),r)) for r in rows[:60]])
