"""Private ranking context stays in memory. It never becomes a search term."""
from verification import clean,canonical,fp,now,objects
import model_bridge as model
import datetime as dt
import time

import lead_value as value
import study_policy
import live_sources as src
from retrieval import clean_preview

import lead_priority as ranking
import discovery

import lead_assessment as assessment
model.PROMPTS['interest']=assessment.PROMPT

class Interest:
    def scope(self,j):
        # Preserve ancestry even when a side trail leaves its originating mind map.
        ancestry={}
        for b in j['front']:
            world=j['auto'] or b.get('relation') in ('adjacent','unclear') or ancestry.get(b['parent'],False)
            if b.get('fixedScope'):world=j['auto'] or b['fixedScope']=='world'
            elif (b.get('director') or {}).get('order') and not j['auto']:world=False
            ancestry[b['id']]=world or b['status'] in ('archive','ignored')
            b['scope']='world' if world else 'map'
            r=b.get('rating')
            if r and r['world']!=world:
                r.update(world=world,points=r['independent'] if world else r['total'])
                r['priority']=r['points']-2*(r['cost']-1)
                if r.get('features'):ranking.calibrate(r,r['features'],b['stage']=='preview')
                b['value']=max(1,(r['points']+10)//20)
    def rank(self,j,b):
        # The same value ordering is used by all jobs and the global exploration list.
        pinned=int(bool(b.get('manual')) or not b['ref'])
        order=(b.get('director') or {}).get('order') or 0
        return pinned,(b.get('manualOrder') or (10000-order if order else discovery.group(b))),int(bool(b.get('bridge'))),study_policy.bias(j,b),int(bool(b['rnd'])),b['priority'],-b['created']
    def set_interest(self,text):
        profile=clean(text,3500)
        with self.lock:
            if getattr(self,'interest',None)==profile:return
            self.interest=profile
            self.signature=fp('interest-2',profile) if profile else 'empty'
            # Opening a different profile must not erase a paused map's reviewed branches.
            # Frontier.dispatch compares the signature when the study is resumed.
            for j in self.jobs.values():
                if j['status']!='paused':self.rescreen(j)
            self.wake.set()
    def rescreen(self,j):
        if j.get('signature')==self.signature:
            self.scope(j);return
        j.pop('directorPlan',None)
        for b in j['front']:
            if b.get('userHold') or not b['ref'] or b.get('manual') or b['status']=='ignored' or b.get('decision')=='discard':continue
            if b['status'] in ('complete','running','waiting','ready','held','review','pending','archive'):
                self.reset_rating(b)
        for f in j['findings']:f.pop('relevance',None)
        if j['status']=='done':j['status']='running'
        self.scope(j)
        j.update(signature=self.signature,review_after=0,filtering=False)
        self.save(j)
    def reset_rating(self,b):
        if (b.get('director') or {}).get('original'):b['q']=b['director']['original']
        if b.get('rawLabel'):
            b['label']=b.pop('rawLabel');b['q']=b.pop('rawQuery',b['q'])
            b.pop('repairedFrom',None);b.pop('rewriteProof',None)
        for key in ('manualOrder','fixedScope','seenByDecision','director','rating','initialRating','decision','preview','previewCache','reviewFailures','previewFailures','legacyRating'):
            b.pop(key,None)
        if b['stage']=='preview':b['stage']='search'
        b.update(status='review',hint='等待价值评估',relation='',value=0)
    def upgrade_ratings(self,j):
        # Don't reopen completed work or mutate paused tasks merely by opening the app.
        if j.get('leadVersion')==1:return
        count=0
        for b in j['front']:
            if (not b['ref'] or b.get('manual') or b.get('bridge') or b['rnd']
                or b.get('rating') or b['stage']!='search'):continue
            if b['status']=='ready' or b['status']=='archive' and b.get('relation')=='unclear':
                old=dict(value=b.get('value'),relation=b.get('relation'))
                self.reset_rating(b)
                b['legacyRating']=old
                count+=1
        j['leadVersion']=1
        if count:self.log(j,f'旧队列 · {count} 条未读线索等待分批评估')
        self.save(j)
    def compare_queue(self,j):
        # Revisit unstarted leads once the first real route catalog is available.
        # Reuse the ordinary review lane and its budget. Leave finished and pinned work alone.
        if (not self.interest or not self.enabled(j) or not j['cfg']['ai'] or j.get('filtering')
            or not ((j.get('outline') or {}).get('groups') or j.get('priorMethods') or j.get('auto'))):return
        waiting=[b for b in j['front'] if not b.get('director') and b.get('rating') and not b['rating'].get('features',{}).get('compared')
                 and b.get('ref') and not b['rnd'] and not b.get('manual') and not b.get('bridge')
                 and b['status']=='ready' and b['stage'] in ('preview','search') and not b.get('previewCache')]
        if not waiting or not any(not v.get('observation') for v in ranking.catalog(j,self.jobs.values())):return
        for b in waiting:
            old=b['rating']
            self.reset_rating(b)
            b.update(legacyRating=old,hint='待对照已知办法，复核信息增量')
        self.log(j,f'按已知办法复核 {len(waiting)} 条未读线索，优先寻找新路径')
        self.save(j)
    def world_score(self,j,b,rel):
        parent=next((x for x in j['front'] if x['id']==b['parent']),{})
        return bool(j['auto'] or rel in ('adjacent','unclear') or parent.get('scope')=='world'
                    or parent.get('status') in ('archive','ignored'))
    def can_preview(self,j,b):
        return bool(not b['rnd'] and not b.get('manual') and not b.get('bridge') and
            b['stage'] in ('search','preview') and b['ref'].get('source') in j['cfg']['sites']
            and (value.term_for(b) or (b.get('director') or {}).get('order') and b.get('q')))
    def rating_input(self,j,batch,context):
        by_id={b['id']:b for b in j['front']}
        labels={k:b['label'] for k,b in by_id.items()}
        sites=j['cfg']['sites']
        rows=[]
        for i,b in enumerate(batch,1):
            if 'statement' in b:
                rows.append(dict(id=i,term=b['name'],statement=b['statement'],via=b.get('priorRoute') or labels.get(b['route'],''),
                        excerpt=clean_preview(b['support'][0]['quote'])[:110]))
                continue
            ref=b.get('newRef') or b['ref']
            quote=b.get('bridge',{}).get('hypothesis') or ref.get('quote','')
            trail=[];p=b
            for _ in range(6):
                p=by_id.get(p['parent'])
                if not p:break
                if p['label']!=j['topic']:trail.append(clean_preview(p['label'])[:62])
            if b.get('priorRoute'):trail.insert(0,clean_preview(b['priorRoute'])[:62])
            rows.append(dict(id=i,term=b['label'],inquiry=b.get('inquiry'),hypothesis=bool(b.get('hypothesis')),via=b.get('priorRoute') or labels.get(b['parent'],''),trail=trail[::-1],
                    kind=ref.get('kind',''),excerpt=clean_preview(quote)[:150] if ref.get('source') in sites else ''))
        topics=[canonical(x['term']) for x in rows]
        known=[clean_preview(f['statement'])[:110] for f in j['findings'] if not f.get('raw')
            and f.get('relevance') in ('direct','adjacent') and all(s['source'] in sites for s in f['support'])
            and any(t and t in canonical(f['statement']) for t in topics)]
        return dict(interests=context,study=j['topic'],known=known[-5:],knownMethods=ranking.catalog(j,self.jobs.values()),candidates=rows)
    def apply_rating(self,b,r,action):
        b.update(rating=r,relation=r['relation'],value=max(1,(r['points']+10)//20),decision=action)
        if action=='preview':
            b.update(stage='preview',status='ready',hint='待预探索 · 先辨认对象，再决定是否深入')
            return
        if b['stage']=='preview':b.update(stage='search',delay=0)
        if action=='deepen':
            done=b['stage']=='complete'
            b.update(status='complete' if done else 'ready',hint='已读' if done else '待深入调查')
        else:
            b.update(status='archive',hint='暂存观察 · 等待新出处' if action=='watch' else '仅保留出处')
            if r.get('tier') in ('C','D','X'):b['hint']=r['tierLabel']+' · '+r['tierReason']
            if action=='watch' and r.get('methodName') and r.get('features',{}).get('novelty') in ('instance','repeat'):
                b['hint']=r['novelty']+' · '+r['methodName']
    def preview_material(self,j,b,sites,valid):
        term=value.term_for(b)
        if (b.get('director') or {}).get('order') and b.get('q'):term=b['q']
        self.signal(j,b,'预探索 · 核对其他原文')
        rows=value.local_context(self,j['id'],term,b['ref'],sites)
        local=len(rows);log=[]
        if not value.sufficient(rows):
            choices=[s for s in src.DOMESTIC+src.ABROAD if s in sites]
            choices.sort(key=lambda s:(s in src.ABROAD,s!=b['ref']['source']))
            if 'web' in choices:
                choices.remove('web')
                if src.web_search.ready(background=True):choices.insert(1,'web')
            seen={(x['source'],x['thread']) for x in rows}
            for site in choices[:2]:
                if not valid():raise InterruptedError
                with self.sites[site]:
                    if not valid():raise InterruptedError
                    cfg=dict(j['cfg'],depth=1,parts=1,asr=False,ocr=False,_discover=True,_preview=True)
                    result=self.reader.fetch(site,term,cfg,valid,lambda note:self.signal(j,b,'预探索 · '+note))
                if not valid():raise InterruptedError
                hits=result.get('candidates',[])
                added=0
                for row in hits:
                    if row.get('source')!=site or (site,row.get('thread')) in seen:continue
                    x=value.snippet(row,term,False)
                    if not x or any(canonical(x['quote'])==canonical(y['quote']) for y in rows):continue
                    seen.add((site,x['thread']));rows.append(x);added+=1
                    if added==3:break
                log.append(dict(site=site,selected=added,failed=bool(result.get('errors'))))
                if value.sufficient(rows):break
        return dict(rows=rows,local=local,log=log,sites=list(sites))
    def preview_lead(self,j,b):
        with self.lock:
            signature=self.signature
            sites=tuple(j['cfg']['sites'])
            def valid():
                return (self.still(j,b) and b['stage']=='preview' and self.signature==signature
                        and tuple(j['cfg']['sites'])==sites and j['cfg']['ai'])
            if not valid():raise InterruptedError
            if not self.can_preview(j,b):
                self.apply_rating(b,b['rating'],'watch')
                b['hint']='来源或权限已变化，暂存观察'
                return
            cache=b.get('previewCache')
            data=self.rating_input(j,[b],self.interest)
        if not cache or cache['sites']!=list(sites):
            cache=self.preview_material(j,b,sites,valid)
            with self.lock:
                if not valid():raise InterruptedError
                j['spent']+=len(cache['log'])
                if not cache['rows'] and cache['log'] and all(x['failed'] for x in cache['log']) and not b.get('previewFailures'):
                    b.update(status='waiting',delay=now()+600,hint='预探索来源暂不可用，稍后重试',previewFailures=1)
                    self.log(j,b['label']+' · '+b['hint'])
                    return
                b['previewCache']=cache
                self.save(j)
        rows=cache['rows'];rating=b['rating'];refs=[]
        if rows:
            self.signal(j,b,f'预探索 · 根据 {len(rows)} 段补充材料重新评分')
            data['candidates'][0]['preview']=value.payload(rows)
            with self.models:
                if not valid():raise InterruptedError
                with model.charging(model.lane_for(j,b)):
                    answer=self.assess_candidates(j,data,valid)
            if not valid():raise InterruptedError
            if '额度' in answer.get('error',''):
                with self.lock:
                    if not model.budget(j['cfg']['limit'])['remaining'] and not any(x.get('firstTurn') and x['status']=='running' for x in j['front']):
                        self.wait_budget(j)
                raise InterruptedError
            items=objects(answer.get('value',{}).get('items'))
            x=items[0] if len(items)==1 and str(items[0].get('id'))=='1' else {}
            rating=value.evaluate(x,self.world_score(j,b,x.get('relation')))
            if not rating or not isinstance(x.get('basis'),list):
                with self.lock:
                    if not valid():raise InterruptedError
                    n=b.get('previewFailures',0)+1;b['previewFailures']=n
                    if n<3:
                        b.update(status='waiting',hint='预探索评分未完成，保留材料重试',delay=now()+120*n)
                        return
                    rating=b['rating']
            else:
                refs=value.cited(rows,x['basis'])
                if refs:
                    facts=ranking.signals(b,x,refs,data['knownMethods'])
                    facts['checked']=True
                    if x.get('role') in ('path','condition','mechanism') and x.get('gap')!='meaning':
                        facts['role']=x['role']
                    ranking.calibrate(rating,facts,False)
        with self.lock:
            if not valid():raise InterruptedError
            old=b['rating']
            if not refs:
                rating=old.copy()
                if rating.get('features'):ranking.calibrate(rating,rating['features'],False)
            action=value.decide(rating,False,checked=True,supported=bool(refs))
            b.update(initialRating=old,preview=dict(at=now(),local=cache['local'],count=len(rows),
                     log=cache['log'],refs=refs))
            b.pop('previewCache',None)
            if refs and (b.get('director') or {}).get('order') and rating.get('relation')=='direct':action='deepen'
            self.apply_rating(b,rating,action)
            if not refs:
                b['hint']='暂存观察 · '+('没有可核对的新材料' if not rows else '补充材料未提供有效依据')
            self.scope(j)
            self.log(j,f"预探索 · {b['label']} · 本地 {cache['local']} 段 / 公开检索 {len(cache['log'])} 次 · "
                     +f"{old['points']} → {rating['points']} 分 · {b['hint']}")
            self.save(j)
    def assess_candidates(self,j,data,valid):
        """Use the caller's budget lane. Only re-read conflicting classifications once."""
        def ask(payload):
            return self.team.call('interest',payload,j['cfg']['limit'],j=j,share=False,valid=valid)
        original=ask(data)
        rows=objects(original.get('value',{}).get('items'))
        for x in rows:
            x.pop('_secondRead',None)
            x.pop('_firstTier',None)
        targets={str(x.get('id')):x for x in rows if discovery.needs_review(x)}
        candidates=[q for q in data['candidates'] if 'statement' not in q and str(q['id']) in targets]
        for start in range(0,len(candidates),4):
            if not valid():break
            batch=candidates[start:start+4]
            lookup={str(i):q['id'] for i,q in enumerate(batch,1)}
            review=ask(dict(data,candidates=[dict(q,id=i) for i,q in enumerate(batch,1)],semanticReview=True))
            if '额度' in review.get('error',''):break
            items=objects(review.get('value',{}).get('items'))
            for x in items:
                key=str(x.get('id'))
                if key not in lookup or sum(str(v.get('id'))==key for v in items)!=1:continue
                if not discovery.valid(x) or not value.evaluate(x,False):continue
                if not isinstance(x.get('basis'),list):continue
                target=targets[str(lookup[key])]
                update=dict(x,id=lookup[key],_secondRead=True,_firstTier=target['tier'])
                target.clear()
                target.update(update)
        return original
    def decisions_eligible(self,j,b):
        from decision_agent import permitted
        return permitted(self,j,b)
    def inspect(self,j,batch,signature,context):
        try:
            with self.lock:
                data=self.rating_input(j,batch,context)
                sites=tuple(j['cfg']['sites'])
                import research_space
                data['sharedResearch']=research_space.context(self,j,j['topic'])
            local=ranking.local_signals(self,j['id'],[b for b in batch if 'statement' not in b],sites)
            for b,row in zip(batch,data['candidates']):
                if 'statement' not in b:row['context']=local.get(b['id'],[])
            with self.models:
                if not self.enabled(j) or signature!=self.signature or sites!=tuple(j['cfg']['sites']):return
                with model.charging(self.review_lane(j,batch[0])):out=self.assess_candidates(j,data,lambda:self.enabled(j) and signature==self.signature and sites==tuple(j['cfg']['sites']))
            with self.lock:
                if not self.enabled(j) or signature!=self.signature or sites!=tuple(j['cfg']['sites']):return
                if 'error' in out:
                    if '额度' in out['error'] and '保底' not in out['error'] and not any(b.get('firstTurn') and b['status']=='running' for b in j['front']):
                        j.update(status='quota',hint='今日共享额度已用完',delay=int(time.mktime((dt.date.today()+dt.timedelta(days=1)).timetuple())))
                    raise RuntimeError()
                results={}
                for x in objects(out['value'].get('items')):
                    k=str(x.get('id'))
                    if k in results:results[k]=None
                    else:results[k]=x
                accepted=0;count=0
                for i,b in enumerate(batch,1):
                    if 'statement' not in b and b['status']!='review':continue
                    x=results.get(str(i))
                    if not x or x.get('relation') not in ('direct','adjacent','none','unclear'):continue
                    rel=x['relation']
                    if 'statement' in b:
                        count+=1;b['relevance']=rel;b['initialReviewDone']=True
                        accepted+=int(rel in ('direct','adjacent'))
                        continue
                    r=value.evaluate(x,self.world_score(j,b,rel))
                    if not r:continue
                    count+=1
                    can_preview=self.can_preview(j,b)
                    facts=ranking.signals(b,x,local.get(b['id'],[]),data['knownMethods'])
                    ranking.calibrate(r,facts,False)
                    action=value.decide(r,can_preview)
                    if b.get('carried') and rel not in ('direct','adjacent'):
                        action='watch'
                    if action=='preview':ranking.calibrate(r,facts,True)
                    if b['rnd'] or b['stage']=='complete' or (b.get('bridge') and r.get('tier') not in ('C','D','X')):
                        action='deepen' if rel in ('direct','adjacent') else 'archive'
                    b.pop('legacyRating',None)
                    self.apply_rating(b,r,action)
                    if (self.team.policy['enabled'] and not b['rnd'] and not b.get('preview') and rel!='none'
                        and not b.get('bridge') and self.decisions_eligible(j,b)):
                        from decision_agent import wait
                        wait(b)
                    accepted+=int(action in ('preview','deepen'))
                for b in batch:
                    if 'statement' not in b and b['status']=='review':
                        b['reviewFailures']=b.get('reviewFailures',0)+1
                        if b['reviewFailures']>=3:
                            b.update(status='archive',decision='watch',hint='评分格式不完整，保留待观察')
                self.scope(j)
                if not count:raise RuntimeError()
                self.log(j,f'初筛 {count} 条 · 待决策 {sum(b.get("status")=="pending" for b in batch)} 条')
                j['review_after']=0
        except Exception:
            with self.lock:
                if signature==self.signature:
                    j['review_after']=now()+120
                    self.log(j,'相关性判断未完成，保留线索，稍后重试')
        finally:
            with self.lock:
                j['filtering']=False
                if self.jobs.get(j['id']) is j:self.save(j)
                self.wake.set()
    def review_lane(self,j,x):
        if 'statement' not in x:return model.lane_for(j,x)
        origin=next((b for b in j['front'] if b['id']==x.get('route')),{})
        lane=model.lane_for(j,origin)
        return 'study' if lane=='question' and x.get('initialReviewDone') else lane
    def pending_reviews(self,j,wallet):
        if not self.interest or not j['cfg']['ai']:return []
        pending=[x for x in j['front'] if x['status']=='review']
        pending.sort(key=lambda x:(bool(x.get('carried')),not x['rnd'],bool(x.get('legacyRating')),-x.get('legacyRating',{}).get('priority',0),-x['priority'],x['created']))
        # Fresh evidence shouldn't wait behind a large migration of old, unvisited branches.
        facts=[f for f in j['findings'] if not f.get('relevance')]
        pending=([f for f in facts if not f.get('priorRoute')]+[b for b in pending if not b.get('carried')]
                 +[f for f in facts if f.get('priorRoute')]+[b for b in pending if b.get('carried')])
        groups={}
        for x in pending:
            lane=self.review_lane(j,x)
            if model.available(wallet,lane):groups.setdefault(lane,[]).append(x)
        if 'question' in groups:return groups['question'][:8]
        return next(iter(groups.values()),[])[:8]
    def screen_batch(self,j,wallet=None):
        if now()<j.get('review_after',0) or (self.filters and not self.filters.done()):return
        pending=self.pending_reviews(j,wallet or model.budget(j['cfg']['limit']))
        if not pending:return
        j['filtering']=True
        self.filters=self.judge.submit(self.inspect,j,pending,self.signature,self.interest)
