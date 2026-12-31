"""One temporary reader process. Never write credentials to the collector's shared config."""
import json
import sys
from pathlib import Path
import bili_profiles as profiles

def bind(br,request):
    auth=request['auth']
    if auth:profiles.sdk('check',auth=auth)
    def invoke(action,params,config,timeout):
        if action not in br.READS and action!='media_download':raise ValueError('未授权的读取操作')
        media=json.loads(config.read_text(encoding='utf8'))['media'] if action=='media_download' else None
        try:return profiles.sdk(action,params,auth,request['state'],media,timeout)
        except profiles.Failure as err:raise br.ReaderError(str(err)) from None
    br.invoke=invoke

def run(request):
    sys.path.insert(0,str(profiles.HOME))
    import bili_reader as br
    bind(br,request)
    rows=[]
    def collect(batch):
        start=len(rows)
        rows.extend(batch)
        return dict(received=len(batch),changed=len(batch),ids=list(range(start,len(rows))))
    br.store=collect
    args=request['args']
    if request['op']=='bili-search':meta=br.search(args['query'],args['page'])
    elif request['op']=='bili-read':
        meta=br.read(args['ref'],part=args['part'],page=args['page'],sections=args['sections'],
                     sort=args['sort'],segment=args['segment'],root=args['root'])
    else:raise ValueError('未知读取操作')
    failed=[c.get('code') for c in meta.get('components',{}).values() if c.get('code')]
    error=meta.get('code') or next(iter(failed),'')
    return dict(rows=rows,meta=meta,error=error)

if __name__=='__main__':
    try:result=run(json.load(sys.stdin))
    except profiles.Failure as ex:result=dict(rows=[],meta={},error=str(ex))
    except Exception:result=dict(rows=[],meta={},error='CLI_ERROR')
    sys.stdout.write(json.dumps(result))
