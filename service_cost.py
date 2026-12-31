"""Local estimates only. Rates in thousandths of CNY per million tokens, costs in micro-CNY."""
import agent_models

def rates(raw,models):
    if not isinstance(raw,dict):raise agent_models.ConfigError('模型单价格式无效')
    valid={}
    for model,price in raw.items():
        if model not in models:continue
        if (not isinstance(price,dict) or set(price) not in ({'input','output'},{'input','output','cached'})
            or any(type(n)!=int or not 0<=n<=100000000 for n in price.values())):
            raise agent_models.ConfigError('请为每个计价模型填写有效的输入与输出单价')
        valid[model]=dict(price)
    return valid

def table(con):
    con.execute("""CREATE TABLE IF NOT EXISTS service_cost(
        receipt INTEGER PRIMARY KEY, scope TEXT, lane TEXT, planned INTEGER, estimate INTEGER, 
        input_rate INTEGER, output_rate INTEGER, cache_rate INTEGER, reported TEXT)""")
    con.execute('CREATE INDEX IF NOT EXISTS cost_scope ON service_cost(scope)')

def cost(price,inp,out,cached=None,maximum=False):
    if not price or any(type(n)!=int or not 0<=n<=10**9 for n in (inp,out)):return None
    base=price['input']
    hit=price.get('cached',base)
    if maximum or cached is None:
        base=max(base,hit)
        cached=0
    if type(cached)!=int or not 0<=cached<=inp:return None
    total=(inp-cached)*base+cached*hit+out*price['output']
    return (total+999)//1000

def authorize(con,day,kind,route,scope):
    table(con)
    hold=route.get('_planned')
    for key,gate in route.get('gates',{}).items():
        for field in ('money','studyMoney'):
            cap=gate.get(field)
            if not cap or (field=='studyMoney' and not scope):continue
            if hold is None:raise agent_models.ConfigError('已开启费用预算，请先填写所选模型的单价，未发送')
            sql="""SELECT sum(coalesce(c.estimate,c.planned,0)),
                            count(*)-count(coalesce(c.estimate,c.planned))
                   FROM service_use s LEFT JOIN service_cost c ON c.receipt=s.rowid WHERE s.day=?"""
            args=[day]
            if field=='studyMoney':
                sql+=' AND c.scope=?'
                args.append(scope)
            if key!='default':
                sql+=' AND s.'+('team' if key==route['team'] else 'kind')+'=?'
                args.append(key)
            total,missing=con.execute(sql,args).fetchone()
            if missing:raise agent_models.ConfigError('本日有未定价请求，无法核对预算，本次未发送')
            if (total or 0)+hold>cap*10000:
                raise agent_models.ConfigError(('单题' if field=='studyMoney' else '当日')+'剩余预算不足以预留本次请求，未发送')

def reserve(con,route,scope,lane):
    p=route.get('price') or {}
    con.execute('INSERT INTO service_cost VALUES(?,?,?,?,NULL,?,?,?,NULL)',
                (route['_receipt'],scope,lane,route.get('_planned'),p.get('input'),p.get('output'),p.get('cached')))

def settle(con,route,meta):
    usage=meta or {}
    inp,out=usage.get('input'),usage.get('output')
    amount=cost(route.get('price'),inp,out,usage.get('cached'))
    if type(usage.get('tokens'))==int and amount is not None and usage['tokens']>inp+out:
        amount=None
    con.execute("UPDATE service_cost SET estimate=?,reported=? WHERE receipt=?",
                (amount,str(usage.get('model') or '')[:160],route['_receipt']))

def today(con,day):
    table(con)
    rows=con.execute("""SELECT s.kind,s.team,s.provider,s.model,s.effort,s.source,s.status,count(*),max(s.sent),
        sum(s.input),sum(s.output),sum(s.cached),sum(s.total),count(s.total),
        c.lane,c.scope,c.reported,sum(c.estimate),count(c.estimate),
        sum(case when c.estimate is null then c.planned end)
        FROM service_use s LEFT JOIN service_cost c ON c.receipt=s.rowid
        WHERE s.day=? GROUP BY s.kind,s.team,s.provider,s.model,s.effort,s.source,s.status,c.lane,c.scope,c.reported
        ORDER BY max(s.sent) DESC""",(day,)).fetchall()
    keys=('kind','team','provider','model','effort','source','status','count','last',
          'input','output','cached','total','known','lane','scope','reported','cost','priced','held')
    return {'items':[dict(zip(keys,row)) for row in rows]}
