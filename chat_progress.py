"""Same-request chat progress. No temporary files, logs or cross-room queues."""
import contextvars
import json
import threading
from contextlib import contextmanager

_current=contextvars.ContextVar('chat_progress',default=None)


def current():
    return _current.get()


@contextmanager
def stream(handler,show_thoughts):
    handler.send_response(200)
    handler.send_header('Content-Type','application/x-ndjson; charset=utf-8')
    handler.send_header('Cache-Control','no-store')
    handler.send_header('Connection','close')
    handler.end_headers()
    handler.close_connection=True
    lock=threading.Lock()
    broken=False
    def publish(kind,**fields):
        nonlocal broken
        if broken or (kind=='thinking' and not show_thoughts):return
        row=json.dumps(dict(event=kind,**fields),ensure_ascii=False).encode('utf8','replace')+b'\n'
        with lock:
            try:
                handler.wfile.write(row)
                handler.wfile.flush()
            except OSError:broken=True
    token=_current.set(publish)
    try:
        yield publish
    except Exception:
        publish('result',result={'error':'本轮对话中断，请检查模型服务和工具状态后重试。'})
    finally:_current.reset(token)


def progress(event,publish):
    choices=event.get('choices') if isinstance(event,dict) else None
    if not choices or not isinstance(choices,list) or not isinstance(choices[0],dict):return
    choice=choices[0]
    if choice.get('index',0)!=0:return
    msg=choice.get('delta') or choice.get('message')
    if not isinstance(msg,dict):return
    # Only explicit response fields from the selected third-party endpoint.
    for name in ('reasoning_summary','reasoning_content','reasoning'):
        value=msg.get(name)
        if isinstance(value,str) and value:
            publish('thinking',text=value[:16000])
            return


def request(client,body,publish):
    import httpx
    publish('model')
    with client.stream('POST','chat/completions',json=body) as response:
        response.raise_for_status()
        if 'event-stream' not in response.headers.get('content-type',''):
            response.read()
            try:progress(response.json(),publish)
            except ValueError:pass
            return response
        # Keep the normal completion parser authoritative even during streaming.
        lines=[]
        for line in response.iter_lines():
            lines.append(line)
            if line.startswith('data:'):
                try:progress(json.loads(line[5:]),publish)
                except ValueError:pass
        return httpx.Response(200,request=response.request,headers={'content-type':'text/event-stream'},
                              text='\n'.join(lines))
