"""Read only the public Bilibili collection. The offline page never needs the source database."""
import json, sqlite3, re, pathlib, shutil, sys, webbrowser
import install_layout
ROOT=pathlib.Path(__file__).resolve().parent
OUT=ROOT.parent.parent/'outputs'/'一线千寻-完整前端'
DB=install_layout.DATA/'local-collection.sqlite3' if install_layout.RELEASE else ROOT.parent/'shiwen-cruise'/'data'/'cruise.sqlite3'
def text(v): return v if isinstance(v,str) else ''
def read_items(raw,bv,engine):
    data=json.loads(raw or '{}')
    for item in data.get('items',[]):
        doc=item.get('evidence') or {}
        quote=text(item.get('claim'))
        url=text(doc.get('url'))
        if quote and quote in text(doc.get('text')) and re.fullmatch(r'https://www\.bilibili\.com/video/'+bv+r'/?(?:\?t=\d+|#reply\d+)?',url):
            yield dict(engine=engine,name=item['name'],claim=quote,body=doc['text'],kind=doc['kind'],url=url,
                       time=doc.get('start'),question=text(item.get('insight')),ask=text(item.get('ask')),
                       domain=data['domain'],topic=text(item.get('topic')))
def extra(records):
    library=DB.parent/'library'/'research.db'
    if not library.exists():return
    flags='?mode=ro' if library.with_suffix('.db-wal').exists() else '?mode=ro&immutable=1'
    with sqlite3.connect(library.as_uri()+flags,uri=True,timeout=5) as con:
        for v in records:
            rows=con.execute("""select kind,body,start,url from docs where source='bilibili' and thread=? and part=1
                and kind in ('asr','transcript','comment','video') order by start,id limit 8000""",(v['bv'],))
            v['text']=[]
            for kind,body,t,url in rows:
                if not body:continue
                if kind=='comment' and not re.fullmatch(r'https://www\.bilibili\.com/video/'+v['bv']+r'/?#reply\d+',url or ''):continue
                v['text'].append([kind,body,t,url.split('#')[-1] if kind=='comment' else ''])

def snapshot():
    if not DB.is_file():return []
    records=[]
    flags='?mode=ro' if DB.with_suffix('.sqlite3-wal').exists() else '?mode=ro&immutable=1'
    with sqlite3.connect(DB.as_uri()+flags,uri=True,timeout=8) as con:
        con.execute('pragma query_only=ON')
        for bv,title,author,lane,created,cov,regular,flash in con.execute("""SELECT v.bv,v.title,v.author,v.lane,v.created,v.coverage,v.result,f.result
                FROM videos v LEFT JOIN flash_notes f ON v.bv=f.bv ORDER BY v.created DESC LIMIT 600"""):
            if not re.fullmatch(r'BV[A-Za-z0-9]{10}',bv): continue
            c=json.loads(cov)
            items=[*read_items(flash,bv,'Flash'),*read_items(regular,bv,'Qwen')]
            records.append(dict(bv=bv,title=title,author=author,lane=lane,at=created,notes=items,
                duration=c.get('duration',0),sub=c.get('subtitles',0),asr=c.get('asr',0),comments=c.get('comments',0),parts=c.get('parts',1),speech=c.get('speech','')))
    extra(records)
    return records
def html():
    records=snapshot()

    raw=json.dumps(records,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e')
    page=(ROOT/'shell.html').read_text(encoding='utf8')
    import base64
    icon=base64.b64encode((ROOT/'shiwen.ico').read_bytes()).decode()
    page=page.replace('</head>','<link rel="icon" type="image/x-icon" href="data:image/x-icon;base64,'+icon+'"></head>')
    page=page.replace('<!--STYLE-->','<style>'+'\n'.join((ROOT/f).read_text(encoding='utf8') for f in ('style.css','edition.css','agents.css','crew.css','control.css','interaction.css','continuity.css','thread.css'))+'</style>')
    from workspace_reads import READS, PROPOSALS
    catalog=json.dumps(dict(reads=READS,actions=PROPOSALS),ensure_ascii=False)
    js='const harnessCatalog='+catalog+';\n'+'\n'.join((ROOT/f).read_text(encoding='utf8') for f in ['icons.js','core.js','covers.js','world.js','maps.js','pages.js','reader.js','workspace.js','review.js','layout.js','mind.js','chat_media.js','assistant.js','online.js','atlas_changes.js','life_ui.js','recall.js','solutions.js','agents.js','crew.js','control.js','explorer.js','chat_actions.js','map_editor.js','goal_editor.js','conversations.js','map_tools.js','lead_report.js','outline.js','reading_tools.js','study_links.js','preservation.js','sources_ui.js','notebook.js','access_ui.js','web_search.js','decisions.js','edition_ui.js','route_review.js','thread.js','today_updates.js','longform.js','instrument.js','memory_ui.js','chronicle.js','spaces_ui.js','chat_objects.js','walk.js','actions.js'])
    assert '</script' not in js.lower()
    page=page.replace('<!--SCRIPT-->','<script>\n(()=>{\n"use strict";\nconst records='+raw+';\n'+js+'\n})();\n</script>')
    return page
def build():
    page=html()
    OUT.mkdir(exist_ok=True)
    target=OUT/'一线千寻-知识世界.html'
    tmp=target.with_suffix('.tmp')
    tmp.write_text(page,encoding='utf8')
    tmp.replace(target)
    print(target, target.stat().st_size)
    if '--open' in sys.argv:webbrowser.open(target.as_uri())
if __name__=='__main__':build()
