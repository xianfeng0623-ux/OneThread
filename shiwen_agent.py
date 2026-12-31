"""Shiwen model and scoped tools for Hugging Face smolagents. See vendor/HARNESS.md."""
import json
import chat_progress
import time

from pathlib import Path
import sys
from threading import Lock

# Isolate project libraries from the shared venv. No package install or download at runtime.
lib=str(Path(__file__).resolve().parent/'vendor'/'harness')
if lib not in sys.path:sys.path.append(lib)
from smolagents import ToolCallingAgent, Tool, Model
from smolagents.models import ChatMessage, ChatMessageToolCall, ChatMessageToolCallFunction, MessageRole
from smolagents.monitoring import LogLevel
from workspace_reads import available, granted, READS, PROPOSALS, lookup, page

MAX_READS=16
MAX_BATCH=4
MAX_SECONDS=270
FIELDS=('action','id','node','route','routes','ref','query','scope','doc','kind','source','offset','finding')


def signature(tool):
    return json.dumps({k:v for k,v in tool.items() if k in FIELDS and v not in (None,'',0)},sort_keys=True,ensure_ascii=False)


def compact_context(rows):
    # Keep the latest observations intact and preserve handles for earlier pages.
    budget=22000
    result=[]
    for row in reversed(rows):
        size=len(json.dumps(row,ensure_ascii=False))
        if size>budget and result:
            row=dict(row,items=[{k:v for k,v in item.items() if k in
                ('id','node','route','doc','ref','title','name','finding','status')}
                for item in row['items'][:6]],abbreviated=True)
        result.append(row)
        budget-=min(size,budget)
    return result[::-1]


def normalize_tool(tool):
    if isinstance(tool,str):return dict(action=tool)
    if not isinstance(tool,dict) or 'action' in tool:return tool
    name=tool.get('name')
    args=tool.get('arguments',{})
    if isinstance(args,str):
        try:args=json.loads(args)
        except ValueError:return None
    if isinstance(name,str) and isinstance(args,dict) and args.get('action',name)==name:
        return dict(args,action=name)


def run_agent(body,ask,engine=None):
    data=body['data'].copy()
    work=data.pop('_workbench',None)
    for key in ('availableReads','availableActions','toolResults','readsLeft'):
        data.pop(key,None)
    clean=dict(body,data=data)
    if not isinstance(work,dict) or data.get('webResults') or data.get('attachedImages') or data.get('imageText'):
        return ask(clean)
    room=body.get('room') or 'general'
    if room!='general' and not room.startswith('chat_'):
        work={**work,'jobs':[j for j in work.get('jobs',[]) if j['id']==room],
              'maps':[m for m in work.get('maps',[]) if m['id']==room],
              'library':[s for s in work.get('library',[]) if not s.get('job') or s['job']==room]}
    proposals=granted(work,PROPOSALS)
    if (data.get('runtime') or {}).get('researchAllowed') is False:
        for name in ('search','launch','explore','resume','prioritize'):proposals.pop(name,None)
    if work.get('publicReceipt'):
        proposals.clear()
        data['comparePublic']=True
    shared=dict(notify=chat_progress.current(),body=clean,ask=ask,work=work,context=[],seen=set(),started=time.monotonic(),
                tools=available(work,data,engine),engine=engine,proposals=proposals)
    return run_scoped(shared)


class WorkspaceTool(Tool):
    inputs={'request':{'type':'object','description':'本轮授权范围内的查询参数'}}
    output_type='string'
    def __init__(self,name,description,shared):
        super().__init__()
        self.name=name
        self.description=description
        self.shared=shared

    def forward(self,request:dict)->str:
        state=self.shared
        params=request['params']
        tool=dict(params,action=self.name)
        publish=state.get('notify')
        if publish:publish('tool',index=request['index'],name=READS[self.name])
        try:
            result=lookup(tool,state['work'],state['body']['data'],state['engine'])
        except Exception:
            result=page(tool,[],error='读取未完成，请核对参数。不能据此断言没有资料。')
        result.update(request=tool,at=int(time.time()))
        with state['lock']:
            state['observations'][request['index']]=result
        if publish:publish('read',index=request['index'],count=result['count'],failed=bool(result.get('error')))
        return json.dumps(result,ensure_ascii=False)


class ShiwenModel(Model):
    """Translate the existing JSON gateway into smolagents calls without requiring native tool support."""
    def __init__(self,shared):
        super().__init__(model_id='shiwen-chat')
        self.state=shared
        self.turn=0

    def generate(self,messages,tools_to_call_from=None,**kwargs):
        state=self.state
        self.turn+=1
        def emit(calls):
            return ChatMessage(role=MessageRole.ASSISTANT,content='',tool_calls=[
                ChatMessageToolCall(function=ChatMessageToolCallFunction(arguments=args,name=action),
                   id=f'call_{self.turn}_{i}',type='function') for i,(action,args) in enumerate(calls)])
        def end():
            return emit([('final_answer',{'answer':'done'})])
        def stop(reason):
            state['result']=dict(value=dict(answer=reason+'，未修改任何内容。',refs=[]))
            return end()
        # Preserve the order in which the model requested tools, even if they finish out of order.
        state['context']=[v for _,v in sorted(state['observations'].items())]
        if time.monotonic()-state['started']>MAX_SECONDS:return stop('本轮读取超时')
        if len(state['context'])!=len(state['seen']):return stop('工具没有返回完整结果')
        left=MAX_READS-len(state['context'])
        if self.turn==1 and state['work'].get('publicReceipt'):
            if 'read_search' not in state['tools']:return stop('本轮未授权读取公开检索结果')
            state['seen'].add(signature(dict(action='read_search')))
            return emit([('read_search',dict(request=dict(index=0,params={})) )])
        registered={t.name:t.description for t in tools_to_call_from if t.name in state['tools']}
        data=dict(state['body']['data'],toolResults=compact_context(state['context']),readsLeft=left,
                  availableReads=registered if left else {},availableActions=state['proposals'] if left else {})
        result=state['ask'](dict(state['body'],data=data))
        state['result']=result
        value=result.get('value')
        if not isinstance(value,dict):return end()
        single=normalize_tool(value.get('tool'))
        batch=value.pop('tools',None)
        if isinstance(batch,dict):batch=[batch]
        if batch and single:return stop('同时收到多种工具格式，请分开请求')
        if isinstance(batch,list):
            batch=[normalize_tool(t) for t in batch]
            if len(batch)==1:single=batch.pop()
        if single:value['tool']=single
        action=single.get('action') if isinstance(single,dict) else None
        if not left and (action or batch):return stop('达到本轮读取上限')
        if not isinstance(batch,list) or not batch:
            if action=='status' and 'read_status' not in registered:return stop('本轮未授权查看后台状态')
            if not action or (isinstance(action,str) and (action in ('status','none') or action in state['proposals'])):return end()
            batch=[single]
        if any(not isinstance(t,dict) or not isinstance(t.get('action'),str) or t['action'] not in registered for t in batch):
            return stop('请求的工具不在本轮读取权限内')
        requests=[]
        for tool in batch:
            if len(requests)>=min(left,MAX_BATCH):break
            if not isinstance(tool,dict) or not isinstance(tool.get('action'),str):continue
            name=tool['action']
            if name not in registered:return stop('请求的工具不在本轮读取权限内')
            if any(not isinstance(v,str) or len(v)>240 for k,v in tool.items() if k in FIELDS and k not in ('offset','routes') and v is not None):
                return stop('读取参数格式有误')
            if 'routes' in tool and not (isinstance(tool['routes'],list) and len(tool['routes'])<=12 and all(isinstance(v,str) for v in tool['routes'])):
                return stop('比较线索的参数格式有误')
            key=signature(tool)
            if key in state['seen']:continue
            params={k:v for k,v in tool.items() if k in FIELDS and k!='action' and v is not None}
            requests.append((name,dict(request=dict(index=len(state['seen']),params=params))))
            state['seen'].add(key)
        return emit(requests) if requests else stop('已停止重复读取')


def run_scoped(state):
    state.update(lock=Lock(),observations={})
    agent=ToolCallingAgent(model=ShiwenModel(state),tools=[
        WorkspaceTool(k,v,state) for k,v in state['tools'].items()],
        max_steps=MAX_READS+1,max_tool_threads=MAX_BATCH,verbosity_level=LogLevel.OFF,
        add_base_tools=False)
    agent.run(str(state['body']['data'].get('question') or '处理本轮问题'))
    result=state['result']
    value=result.get('value')
    if not isinstance(value,dict):return result
    steps=[];refs=[];evidence=[]
    for r in state['context']:
        steps.append(dict(name=READS[r['action']],count=r['count'],at=r['at'],
                          error=r.get('error',''),query=str(r['request'].get('query') or '')[:72]))
        for item in r['items']:
            for s in item.get('sources',[item]):
                if s.get('ref'):refs.append(s['ref'])
            for src in [item,item.get('origin',{}),*item.get('support',[]),*item.get('against',[])]:
                if src.get('url') and src.get('platform'):
                    evidence.append({k:src.get(k) for k in ('title','url','platform','kind','quote')})
    value.update(steps=steps,readRefs=list(dict.fromkeys(refs)),readSources=list({x['url']:x for x in evidence}.values())[:10])
    tool=value.get('tool')
    action=tool.get('action') if isinstance(tool,dict) else None
    if isinstance(action,str) and action in state['proposals']:
        value.update(answer='请核对拟执行的操作。尚未保存或执行。',summary='',memory='')
    elif action!='status':value.pop('tool',None)
    return result

