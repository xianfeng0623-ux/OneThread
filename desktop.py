"""Desktop UI for local research records with a same-origin model gateway."""
import http.server
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
import build
import knowledge_spaces as spaces
import tray_reminders
import research_api
research=None
tray_icon=None
quit_event=threading.Event()
def shutdown():
    if research:research.closing=True
    quit_event.set()
import model_bridge
import agent_models
import semantic_index
P=pathlib.Path
PORT=18741
HOST=f'127.0.0.1:{PORT}'
BASE='http://'+HOST
last_seen=time.monotonic()
def ui_revision():
    return str(max(p.stat().st_mtime_ns for p in (*build.ROOT.iterdir(),*build.UI.iterdir()) if p.suffix in ('.js','.html','.css') or p.name=='build.py'))
def revision():
    paths=[build.DB,build.DB.parent/'library'/'research.db']
    paths+= [P(str(p)+'-wal') for p in paths]
    paths+=sorted(p for p in (*build.ROOT.iterdir(),*build.UI.iterdir()) if p.suffix in ('.js','.html','.css') or p.name=='build.py')
    return '-'.join(str(p.stat().st_mtime_ns) if p.exists() else '0' for p in paths)
def status():
    if spaces.active!=spaces.MAIN:return {'state':None}
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open('http://127.0.0.1:18739/api/state',timeout=1.5) as s:
            d=json.load(s)
        if d.get('app')=='shiwen-cruise':
            return {'state':d['state'],'spent':d['spent'],'limit':d['settings']['limit']}
    except Exception:
        pass
    return {'state':None}
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        global last_seen
        if (self.path not in ('/updates','/spaces','/tray-reminders','/research-backup','/memory-recall','/web-search','/source-account','/model','/research','/local-search','/mind-sort','/agent-config','/chat-ocr') or self.headers.get('Host')!=HOST or
                self.headers.get('Origin')!=BASE or self.headers.get('Sec-Fetch-Site')!='same-origin' or
                self.headers.get('Content-Type')!='application/json' or self.headers.get('X-Shiwen')!='1'):
            self.send_error(403)
            return
        try:
            count=int(self.headers.get('Content-Length','0'))
            size={'/research-backup':17*1024*1024,'/memory-recall':2_500_000,'/research':8_000_000,'/model':18_200_000,'/chat-ocr':4_501_000,'/local-search':2_500_000,'/mind-sort':2_500_000}
            if not 0<count<=size.get(self.path,120000):raise ValueError()
            body=json.loads(self.rfile.read(count))
            if self.path=='/updates':
                from app.updater.service import command
                result=command(body,shutdown)
            elif self.path=='/web-search':
                import web_search
                try:result=web_search.command(body)
                except ValueError as ex:result={'error':str(ex)[:100] if type(ex) is ValueError else '网页搜索配置无效'}
                except Exception:result={'error':'无法读取或保存本机网页搜索设置'}
            elif self.path=='/spaces':
                try:result=spaces.command(body)
                except ValueError as exc:result={'error':str(exc)[:120]}
                except Exception:result={'error':'请检查本机空间目录与可用端口'}
            elif self.path=='/tray-reminders':
                try:
                    result=dict(items=schedule.sync(body),active=bool(tray_icon and tray_icon.added))
                except ValueError as exc:result={'error':str(exc)}
                except Exception:result={'error':'无法同步托盘提醒，请检查本机存储'}
            elif self.path=='/research-backup':
                import archive_vault
                try:result=archive_vault.command(research,body)
                except ValueError as exc:result={'error':str(exc)[:120]}
                except Exception:result={'error':'备份未完成，请检查快照、目录权限和可用空间。原数据库未替换。'}
            elif self.path=='/memory-recall':
                import memory_bridge
                result=memory_bridge.command(body)
            elif self.path=='/source-account':
                import source_accounts
                try:result=source_accounts.command(body)
                except ValueError as ex:result={'error':str(ex)[:100] if type(ex) is ValueError else '请检查来源配置'}
                except Exception:result={'error':'本机来源操作失败，请检查网络或重新配置'}
            elif self.path=='/chat-ocr':
                import chat_media
                try:result=dict(text=chat_media.recognize(body.get('image')))
                except Exception:result={'error':'本机识字未完成，请换一张清晰截图，或用支持图片的模型。'}
            elif self.path=='/agent-config':
                try:result=model_bridge.service_today() if body.get('op')=='usage' else agent_models.command(body)
                except agent_models.ConfigError as ex:result={'error':str(ex)}
                except Exception:result={'error':'无法保存或读取本机模型配置'}
            elif self.path=='/mind-sort':
                try:result={'plan':research.mind.personal(body)}
                except ValueError as ex:result={'error':str(ex)[:140]}
                except Exception:result={'error':'整理未完成，原图已保留'}
            elif self.path=='/local-search':
                try:
                    import research_space
                    if body.get('unified'):result=research_space.local(research.engine,body)
                    elif body.get('rerank'):
                        if not research.engine.can_semantic:raise ValueError()
                        rows=research_space.records(research.engine)
                        with model_bridge.charging('question'):
                            result=research_space.search(research.engine,body['query'],rows,limit=30,rerank=True,cap=research.engine.prefs.get('limit',500))
                    else:result=semantic_index.search(research.engine.root,body['query'],body['rows'])
                except Exception:result={'error':'本机向量模型暂不可用'}
            elif self.path=='/research':
                try:
                    previous=(research.synced,research.paused)
                    result=research.handle(body)
                    if tray_icon and previous!=(research.synced,research.paused):tray_icon.update()
                except ValueError as ex:result={'error':str(ex)[:150]}
            else:
                if body['kind'] not in ('semantic','chat','research','relevance'):raise ValueError()
                if body['kind']=='chat':
                    import chat_media
                    chat_media.images(body['data'])
                elif count>120000:raise ValueError()
                direct=body['kind']=='chat' or (body['kind'] in ('relevance','research') and body.get('turn')=='question')
                with model_bridge.charging('question' if direct else 'background'):
                    if body['kind']=='chat':
                        from shiwen_agent import run_agent
                        if body.pop('progress',False) is True:
                            import chat_progress
                            with chat_progress.stream(self,body.pop('showThinking',False) is True) as notify:
                                output=run_agent(body,research.engine.team.web,research.engine)
                                notify('result',result=output)
                            last_seen=time.monotonic()
                            return
                        result=run_agent(body,research.engine.team.web,research.engine)
                    else:
                        result=research.engine.team.web(body)
            last_seen=time.monotonic()
            payload=json.dumps(result,ensure_ascii=False).encode('utf8')
        except Exception:
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(payload)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(payload)
    def do_GET(self):
        global last_seen
        if (self.headers.get('Host')!=HOST or self.headers.get('Origin') not in (None,BASE)
             or self.headers.get('Sec-Fetch-Site') not in (None,'none','same-origin')):
            self.send_error(403)
            return
        kind='application/json'
        try:
            if self.path=='/':
                rev=revision()
                from html import escape
                space_name=escape(spaces.active['name'],quote=True)
                space_id=spaces.active['id']
                data=build.html().replace('<html lang=',f'<html data-edition="{"user" if spaces.layout.RELEASE else "local"}" data-space="{space_id}" data-space-name="{space_name}" data-rev="{rev}" data-ui="{ui_revision()}" data-workspace-agent="1" data-model-settings="1" data-team="1" data-editorial="1" lang=',1)
                kind='text/html'
            elif self.path=='/revision':
                data=json.dumps({'app':'shiwen-world','space':spaces.active['id'],'revision':revision(),'ui':ui_revision(),'system':{k:v for k,v in research.status().items() if k in ('resident','paused','synced','jobs','active','roaming','preflight','closing','editor','atlas','mind','updated')} if research else {},'features':'agent-team-v1','editorial':True,'routes':True,'citationReview':True,'followups':True,'citations':True,'imageChat':True,'chatTools':True,'workspaceAgent':True,'chatHarness':3,'goalSync':True,'decisions':True,'leadPriority':5,'sourcesV4':True,'tray':bool(tray_icon and tray_icon.added)})
            elif self.path=='/catalog':
                data=json.dumps(build.snapshot(),ensure_ascii=False,separators=(',',':'))
            elif self.path=='/usage':
                data=json.dumps({'used':model_bridge.reserve(None,0)[0]})
            elif self.path=='/status':
                data=json.dumps(status())
            else:
                self.send_error(404);return
        except Exception:
            self.send_error(503,'Cannot read local collection. Open the offline HTML or retry.');return
        last_seen=time.monotonic()
        packet=data.encode('utf8')
        self.send_response(200)
        self.send_header('Content-Length',str(len(packet)))
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(packet)
def launch(control=False):
    destination=BASE+('/#control' if control else '/#models' if '--models' in sys.argv else '')
    for home in ['ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA']:
        exe=P(os.environ.get(home,''))/'Microsoft/Edge/Application/msedge.exe'
        if exe.is_file():
            subprocess.Popen([str(exe),'--app='+destination,'--no-first-run','--no-default-browser-check','--disable-sync',
                '--disable-background-mode','--user-data-dir='+str(spaces.runtime/'edge')],creationflags=subprocess.CREATE_NO_WINDOW)
            from window_brand import refresh
            refresh()
            return
    webbrowser.open(destination)
def start():
    global PORT,HOST,BASE
    spaces.select_desktop(next((v.split('=',1)[1] for v in sys.argv if v.startswith('--space=')),'personal'))
    PORT=spaces.active['port'];HOST=f'127.0.0.1:{PORT}';BASE='http://'+HOST
    try:
        host=http.server.ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    except OSError:
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(BASE+'/revision',timeout=2) as stream:
                identity=json.load(stream)
                if identity.get('app')!='shiwen-world' or identity.get('space','personal')!=spaces.active['id']:raise ValueError()
        except Exception:
            if '--serve' not in sys.argv and sys.platform=='win32':
                import ctypes
                ctypes.windll.user32.MessageBoxW(0,f'本机端口 {PORT} 正在使用，无法连接到「{spaces.active["name"]}」。请关闭占用该端口的程序后重试。','一线千寻',0x30)
            return
        launch();return
    global research,tray_icon,schedule
    with host:
        schedule=tray_reminders.Schedule(spaces.runtime)
        next_check=0
        research=research_api.Research(root=spaces.runtime/'investigation',video_source=build.snapshot)
        try:
            from tray import Tray
            tray_icon=Tray(research,launch,shutdown)
            if not tray_icon.start():tray_icon=None
        except (ImportError,OSError):
            tray_icon=None
        try:
            if spaces.active['id']=='home' and spaces.layout.RELEASE:
                from app.updater import service as updates
                updates.schedule(quit_event)
            host.timeout=.5
            if '--serve' not in sys.argv:launch()
            while not quit_event.is_set():
                host.handle_request()
                if tray_icon and tray_icon.added and time.monotonic()>=next_check and not quit_event.is_set():
                    next_check=time.monotonic()+10
                    try:schedule.tick(tray_icon.remind)
                    except (OSError,tray_reminders.sqlite3.Error):pass
                # Never leave a resident process running without a usable notification icon.
                if not (tray_icon and tray_icon.added) and time.monotonic()-last_seen>=600:break
        finally:
            if tray_icon:tray_icon.close()
            research.close()
if __name__=='__main__':start()
