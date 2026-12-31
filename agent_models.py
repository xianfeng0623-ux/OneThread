"""Local configuration. Only explicit catalog reads use the network."""
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
import base64, json, re, threading, uuid
import win32crypt
import install_layout

ROOT = Path(__file__).resolve().parent
FILE = install_layout.DATA/'agent-models.json'
LEGACY = install_layout.DATA/'legacy-disabled.dpapi' if install_layout.RELEASE else ROOT.parent/'shiwen-cruise'/'data'/'flash.dpapi'
LOCAL = 'http://127.0.0.1:8327/v1'
ORIGINAL = 'buddy:deepseek-v4-flash'
LOCK = threading.RLock()
AGENTS = {
    '对话与提问': {'chat':'日常对话','guide_report':'公开问题答疑','research':'问题研究与改图','relevance':'本机摘录复核'},
    '自主探索': {'plan':'检索规划','select_hits':'搜索结果筛选','mine':'提取材料','audit':'交叉验证','scout':'发掘新线索','interest':'预探索与价值评分'},
    '关联与回溯': {'interpret':'语义理解','variants':'多义词辨别','connect':'关联历史问题','revisit':'回溯补查'},
    '知识地图': {'semantic':'语义分类','atlas':'领域划分','atlas_split':'细分领域','atlas_cross':'跨领域关联','atlas_check':'归属复核'},
    '协作主管': {'decision_agent':'研究决策官','search_rank':'搜索结果重排','director':'总管','study_lead':'课题研究主管','world_lead':'自主探索主管','knowledge_lead':'知识管理主管'},
    '调查与写作': {'article_write':'深度文章撰写','mind_review':'目录审议','mind_titles':'节点撰稿','mind_proof':'介绍核稿','mind_headlines':'全图标题统编','brief_plan':'简报选题','brief_write':'调查取材','brief_check':'成稿编审','brief_finish':'简报主编 · 终审'},
    '思维导图': {'mind_design':'问题导图主编','mind_sort':'并行归类','mind_audit':'检查错分','mind_align':'统一目录','mind_explain':'撰写解法摘要'},
}
KINDS = set().union(*AGENTS.values())
EFFORTS = {
    'deepseek': {'default':'模型默认','off':'关闭','low':'低','high':'高','max':'最高'},
    'openai': {'default':'模型默认','off':'关闭','minimal':'最低','low':'低','medium':'中','high':'高','xhigh':'极高'},
    'plain': {'default':'模型默认'},
}

class ConfigError(ValueError):
    pass

def initial():
    import knowledge_spaces
    if install_layout.RELEASE:
        return dict(revision='initial',providers=[],default={},roles={})
    return dict(revision='initial',providers=[dict(id='local',name='本机网关',url=LOCAL,mode='auto',
        models=[ORIGINAL,'buddy:deepseek-v4.1-flash','buddy:deepseek-v4-pro'],vault='legacy' if knowledge_spaces.active==knowledge_spaces.MAIN else '')],
        default=dict(provider='local',model=ORIGINAL,effort='off'),roles={})

def protocol(mode, model):
    if mode!='auto':return mode
    return 'deepseek' if 'deepseek-v4' in model.lower() else 'openai'

def endpoint(raw):
    if (not isinstance(raw,str) or not raw or len(raw)>500 or any(c in raw for c in '\\?#')
            or any(ord(c)<33 or ord(c)==127 for c in raw)):
        raise ConfigError('请填入不含密钥、参数或空格的接口地址')
    try:
        u=urlsplit(raw)
        if not u.hostname or u.username is not None or u.password is not None or u.port==0:
            raise ValueError()
    except ValueError:
        raise ConfigError('接入地址无效') from None
    if u.scheme!='https' and not (u.scheme=='http' and u.hostname in ('localhost','127.0.0.1','::1')):
        raise ConfigError('远程接口请使用 HTTPS，本机可使用 HTTP')
    path=u.path.rstrip('/').removesuffix('/chat/completions').rstrip('/')
    return urlunsplit((u.scheme,u.netloc,path,'',''))

def target(cfg,choice):
    if not isinstance(choice,dict):raise ConfigError('请选择模型')
    p=next((p for p in cfg['providers'] if p['id']==choice.get('provider')),None)
    m=choice.get('model')
    if not p or m not in p['models']:raise ConfigError('模型已移除，请重新选择')
    e=choice.get('effort')
    if not isinstance(e,str) or e not in EFFORTS[protocol(p['mode'],m)]:
        raise ConfigError('所选接口格式不支持这个思考选项')
    return dict(provider=p['id'],model=m,effort=e)

def load():
    if not FILE.exists():return initial()
    try:
        cfg=json.loads(FILE.read_text(encoding='utf8'))
        if not isinstance(cfg.get('roles'),dict) or not cfg.get('revision'):raise ValueError()
        from service_cost import rates
        for p in cfg['providers']:
            rates(p.get('rates',{}),p['models'])
            if endpoint(p['url'])!=p['url'] or p['mode'] not in ('auto',*EFFORTS):raise ValueError()
        target(cfg,cfg['default'])
        validate_overrides(cfg)
        return cfg
    except Exception:
        raise ConfigError('本机模型配置无法读取，已停止模型调用') from None

def public(cfg):
    providers=[]
    for p in cfg['providers']:
        item={k:p[k] for k in ('id','name','url','mode','models')}
        item['rates']=p.get('rates',{})
        item['hasKey']=LEGACY.is_file() if p.get('vault')=='legacy' else bool(p.get('vault'))
        providers.append(item)
    return dict(revision=cfg['revision'],providers=providers,default=cfg['default'],
                roles=cfg['roles'],agents=AGENTS,efforts=EFFORTS,teams=cfg.get('teams',{}),
                teamNames=TEAM_NAMES,teamFor=TEAM_FOR,limits=cfg.get('limits',{}))

def model_id(x):
    if not isinstance(x,str) or not re.fullmatch(r'[A-Za-z0-9_.:@/+=~-]{1,160}',x):
        raise ConfigError('请输入有效的模型 ID，每行一个')
    return x

def checked_secret(value):
    if not isinstance(value,str) or len(value)>4096 or any(ord(c)<33 or ord(c)>126 for c in value):
        raise ConfigError('密钥格式有误，请检查空格和换行')
    return value


def list_models(data):
    """Only an explicit user action may read a provider catalog. Never send prompts."""
    import httpx,time
    url=endpoint(data.get('url'))
    secret=checked_secret(data.get('key',''))
    clear=data.get('clearKey') is True
    if clear and secret:raise ConfigError('请取消移除密钥，或清空密钥输入框')
    with LOCK:
        cfg=load()
        if data.get('revision')!=cfg['revision']:raise ConfigError('其他窗口已修改配置，请重新载入')
        if data.get('id'):
            saved=next((p for p in cfg['providers'] if p['id']==data['id']),None)
            if not saved:raise ConfigError('未找到此接入，请重新载入')
            if not secret and not clear and saved.get('vault'):
                if saved['url']!=url:raise ConfigError('地址已变更，需重新填写密钥或明确选择无密钥')
                secret=checked_secret(token(saved))
    headers={'Accept':'application/json','Accept-Encoding':'identity'}
    if secret:headers['Authorization']='Bearer '+secret
    try:
        deadline=time.monotonic()+12
        with httpx.Client(trust_env=False,follow_redirects=False,timeout=8) as client:
            with client.stream('GET',url+'/models',headers=headers) as response:
                if response.status_code in (401,403):raise ConfigError('无权读取模型列表，请检查密钥和服务权限')
                if response.status_code==429:raise ConfigError('服务暂时限流，请稍后再试')
                if response.is_redirect:raise ConfigError('服务返回跳转，请直接填写最终接口地址')
                if not response.is_success:raise ConfigError(f'服务未返回模型列表（HTTP {response.status_code}），请核对基础地址或手动填写')
                body=bytearray()
                for chunk in response.iter_bytes(32768):
                    if len(body)+len(chunk)>4_000_000:raise ConfigError('模型列表过大，请手动填写')
                    if time.monotonic()>deadline:raise ConfigError('获取模型列表超时，请稍后重试')
                    body.extend(chunk)
        result=json.loads(body)
    except ConfigError:raise
    except httpx.TimeoutException:raise ConfigError('获取模型列表超时，请稍后重试') from None
    except (ValueError,RecursionError):raise ConfigError('该地址没有返回兼容的模型列表，可手动填写') from None
    except (OSError,httpx.HTTPError):raise ConfigError('无法连接模型服务，请检查地址和网络') from None
    rows=result.get('data') if isinstance(result,dict) else result
    if not isinstance(rows,list):raise ConfigError('该服务未提供兼容的模型列表，可手动填写')
    ids={}
    skipped=0
    for row in rows:
        try:name=model_id(row.get('id') if isinstance(row,dict) else row)
        except ConfigError:
            skipped+=1
            continue
        if secret and (name==secret or (len(secret)>=8 and secret in name)):continue
        ids[name]=None
        if len(ids)>=10000:break
    if not ids:raise ConfigError('没有找到可添加的模型，请核对权限或手动填写')
    return dict(models=list(ids),partial=bool(skipped or len(ids)>=10000 or isinstance(result,dict) and result.get('has_more')))


def prepare_provider(entry,prior):
    if not isinstance(entry,dict):raise ConfigError('接入配置无效')
    id=entry.get('id')
    if not isinstance(id,str) or not re.fullmatch('[a-zA-Z0-9_-]{1,80}',id):raise ConfigError('接入编号无效')
    name=entry.get('name')
    if not isinstance(name,str) or not 1<=len(name.strip())<=48:raise ConfigError('请为接入服务命名')
    url=endpoint(entry.get('url'))
    mode=entry.get('mode')
    if mode not in ('auto',*EFFORTS):raise ConfigError('请选择接口格式')
    models=entry.get('models')
    if not isinstance(models,list) or not 1<=len(models)<=120:raise ConfigError('每个服务需填写 1 至 120 个模型 ID')
    models=list(dict.fromkeys(map(model_id,models)))
    secret=checked_secret(entry.get('key',''))
    prev=prior.get(id,{})
    vault=''
    if secret:
        encrypted=win32crypt.CryptProtectData(secret.encode('utf8'),'Shiwen',url.encode(),None,None,1)
        vault=base64.b64encode(encrypted).decode('ascii')
    elif prev.get('vault') and entry.get('clearKey') is not True:
        if url!=prev['url']:raise ConfigError('接入地址改变后需重新填写密钥，或明确选择无密钥')
        vault=prev['vault']
    from service_cost import rates
    prices=rates(entry.get('rates',prev.get('rates',{})),models) if not prev or url==prev['url'] else {}
    return dict(id=id,name=name.strip(),url=url,mode=mode,models=models,vault=vault,rates=prices)

def command(data):
    if data.get('op')=='listModels':return list_models(data)
    with LOCK:
        old=load()
        if data.get('op')=='get':return public(old)
        if data.get('op')!='save':raise ConfigError('不支持该操作')
        if data.get('revision')!=old['revision']:raise ConfigError('其他窗口已修改配置，请重新载入')
        entries=data.get('providers')
        if not isinstance(entries,list) or not 1<=len(entries)<=24:raise ConfigError('请保留 1 至 24 个接入服务')
        prev={p['id']:p for p in old['providers']}
        providers=[prepare_provider(p,prev) for p in entries]
        if len({p['id'] for p in providers})!=len(providers) or len({p['name'] for p in providers})!=len(providers):
            raise ConfigError('接入服务名称或编号重复')
        cfg=dict(providers=providers,revision=uuid.uuid4().hex)
        cfg['default']=target(cfg,data.get('default'))
        roles=data.get('roles')
        if not isinstance(roles,dict) or not set(roles)<=KINDS:raise ConfigError('Agent 设置无效')
        cfg.update(roles=roles,teams=data.get('teams',old.get('teams',{})),limits=data.get('limits',old.get('limits',{})))
        validate_overrides(cfg)
        FILE.parent.mkdir(parents=True,exist_ok=True)
        tmp=FILE.with_name('agent-'+cfg['revision']+'.tmp')
        try:
            tmp.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf8')
            tmp.replace(FILE)
        finally:tmp.unlink(missing_ok=True)
        return public(cfg)

def resolve(kind,override=None):
    import knowledge_spaces
    if knowledge_spaces.active!=knowledge_spaces.MAIN and not FILE.exists():
        raise ConfigError('请先为当前知识空间单独设置模型')
    with LOCK:cfg=load()
    if kind not in KINDS:raise ConfigError('未配置该 Agent')
    if override is not None and kind not in ('chat','article_write'):raise ConfigError('此环节不支持临时切换')
    if override is not None and kind=='article_write' and override.get('revision')!=cfg['revision']:
        raise ConfigError('模型设置已变化，请重新预览')
    if override is not None:target(cfg,override)
    choice,sources=effective(cfg,kind,override)
    team=TEAM_FOR[kind]
    gates={k:cfg['limits'][k] for k in ('default',team,kind) if k in cfg.get('limits',{})}
    p=next(p for p in cfg['providers'] if p['id']==choice['provider'])
    return dict(**choice,price=p.get('rates',{}).get(choice['model']),team=team,origin=sources,gates=gates,url=p['url'],vault=p['vault'],name=p['name'],mode=protocol(p['mode'],choice['model']))

def token(t):
    try:
        vault=t['vault']
        if not vault:return ''
        if vault=='legacy':
            if t['url']!=LOCAL:raise ValueError()
            enc,entropy=LEGACY.read_bytes(),None
        else:enc,entropy=base64.b64decode(vault),t['url'].encode()
        return win32crypt.CryptUnprotectData(enc,entropy,None,None,1)[1].decode()
    except Exception:
        raise ConfigError('无法读取此服务的密钥，请到「模型与 Agent」重新填写') from None


# Stable core identities, independent of the number of specialized prompts.
TEAM_NAMES = {'guide':'千寻', 'chief':'研究主管', 'investigator':'调查员', 'analyst':'分析员', 'editor':'编辑'}
TEAM_FOR = {kind: (
    'guide' if kind in ('chat','guide_report') else
    'chief' if kind in {'plan','decision_agent','director','study_lead','world_lead','knowledge_lead'} else
    'investigator' if kind in {'research','select_hits','mine','scout','interest','search_rank','revisit'} else
    'editor' if kind.startswith('brief_') or kind in {'mind_titles','mind_headlines','mind_explain','article_write'} else
    'analyst'
) for kind in KINDS}


def limits(data):
    if not isinstance(data,dict) or len(data)>len(KINDS)+31:
        raise ConfigError('模型限制配置无效')
    out={}
    for key,values in data.items():
        if key not in {'default',*TEAM_NAMES,*KINDS} or not isinstance(values,dict):
            raise ConfigError('未知的模型限制范围')
        for name,num in values.items():
            maximum={'parallel':64,'daily':1000000,'context':10000000,'money':100000000,'studyMoney':100000000}.get(name)
            if not maximum or type(num)!=int or not 1<=num<=maximum:
                raise ConfigError('请输入有效的并发上限、每日请求数和输入字符数')
            out.setdefault(key,{})[name]=num
    return out


def effective(cfg,kind,override=None):
    if not cfg.get('providers'):raise ValueError('请先在设置中接入模型')
    team=TEAM_FOR[kind]
    choice=dict(cfg['default'])
    sources={k:'全局默认' for k in choice}
    for patch,label in ((cfg.get('teams',{}).get(team),TEAM_NAMES[team]),(cfg['roles'].get(kind),'工作环节'),(override,'本次指定')):
        if not patch:continue
        for k,v in patch.items():
            if k in choice:
                choice[k]=v
                sources[k]=label
    return target(cfg,choice),sources


def overrides(cfg,data,names):
    if not isinstance(data,dict) or not set(data)<=names:
        raise ConfigError('Agent 设置无效')
    cleaned={}
    for k,v in data.items():
        if not isinstance(v,dict) or not v or set(v)-{'provider','model','effort'} or ('model' in v)!=('provider' in v):
            raise ConfigError('请选择有效的服务和模型')
        if 'model' in v:target(cfg,{'effort':'default',**v})
        if 'effort' in v and not isinstance(v['effort'],str):raise ConfigError('思考强度无效')
        cleaned[k]=dict(v)
    return cleaned


def validate_overrides(cfg):
    cfg['teams']=overrides(cfg,cfg.get('teams',{}),set(TEAM_NAMES))
    cfg['roles']=overrides(cfg,cfg['roles'],KINDS)
    cfg['limits']=limits(cfg.get('limits',{}))
    for v in cfg['teams'].values():target(cfg,{**cfg['default'],**v})
    for kind in KINDS:effective(cfg,kind)
