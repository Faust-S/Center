"""Disposable source-host integration witness. No production activation."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

root=Path(sys.argv[1]).resolve()
knowledge=Path(sys.argv[2]).resolve()
node_script=Path(__file__).with_suffix('.mjs')
os.chdir(root)
sys.path.insert(0,str(root))
sys.path.insert(0,str(root/'tests'))

def require(ok, code):
    if not ok: raise AssertionError(code)

def rejects(call, code=None):
    try: call()
    except Exception as exc:
        if code is not None: require(str(exc)==code,'REJECTION_CODE')
        return
    raise AssertionError('EXPECTED_REJECTION_MISSING')

def main():
    from runtime.daily_driver_engine import DailyDriverEngine
    from runtime.u01_composition import add_public_program_profiles
    from runtime.program_workflow_input import (prepare_original_program_workflow_task,read_original_program_workflow_result,
        preview_original_program_workflow_task,prepare_confirmed_program_workflow_task)
    from runtime.public_program_task import task_id_for_request
    from runtime.modeling_optimization_u01 import PROGRAM_ID
    from tools.qualify_setup_core_modeling import Surface
    from test_agent067_ortools_allocation import problem
    raw=json.dumps(problem(),ensure_ascii=False,indent=2).replace('\n','\r\n',2)+'\n'
    with tempfile.TemporaryDirectory(prefix='iwxapw-') as folder:
        tmp=Path(folder)
        config=json.loads((root/'config'/'daily-driver.example.json').read_text(encoding='utf-8'))
        config['instance_root']=str(tmp/'instance')
        config['vds_control']['enabled']=False
        add_public_program_profiles(config)
        for p in config['providers']:
            if p['provider_id']==PROGRAM_ID: p['settings']['executable']=str(Path(sys.executable).resolve(strict=True))
        cfg=tmp/'config.json'
        cfg.write_text(json.dumps(config),encoding='utf-8')
        engine=DailyDriverEngine(cfg)
        engine.update_ui_preferences(t3_enabled=False)
        surface=Surface(lambda kind,body:getattr(engine.interaction,kind)(body))
        area=surface.query('public_programs')['workspace_id']
        surface.command('provider_switch',{'slot_id':'workflow_execution','provider_id':PROGRAM_ID},'provider',PROGRAM_ID)
        conn=surface.command('public_program_connect',{'confirmed':True},'provider',PROGRAM_ID)
        require(conn['connected'] is True,'NATIVE_CONNECT')
        epoch=conn['connection_epoch']
        def observe(text,selection=None):
            data={'raw':text,'epoch':epoch}
            if selection is not None: data['selection']=selection
            child=subprocess.run(['node',str(node_script),str(knowledge)],input=json.dumps(data,ensure_ascii=False).encode('utf-8'),
                capture_output=True,check=True,timeout=60)
            return json.loads(child.stdout)
        first=observe(raw)
        selected=first['selection']
        prepared=first['prepared']
        class Port:
            text=raw
            tamper=False
            calls=0
            context_epoch='controlled-epoch'
            def currentBinding(self):
                return {'subjectKind':'PERSONAL','sourceWorkspaceId':selected['workspaceId'],
                    'agentWorkspaceId':area,'contextEpoch':self.context_epoch}
            def readInputs(self,selection):
                self.calls+=1
                p=observe(self.text,selection)['prepared']
                if self.tamper: p['modelingSource']['text']+=' '
                return p
        port=Port()
        def prepare(request_id,confirmed=True):
            return prepare_original_program_workflow_task(engine,source_owner=port,selection=selected,
                request_id=request_id,confirmed=confirmed)
        request='workflow-allocation-0001'
        bad='workflow-allocation-bad-01'
        rejects(lambda:prepare(bad,False),'u01_workflow_original_owner_required')
        port.tamper=True
        rejects(lambda:prepare(bad),'u01_workflow_asset_bytes_changed')
        port.tamper=False
        require(not (engine.core_root/'tasks'/task_id_for_request(bad)/'task.json').exists(),'BAD_TASK_CREATED')
        args={'request_id':bad,'workspace_id':area,'operation':selected['program']['operation'],
            'parameters':selected['program']['parameters'],'connection_epoch':epoch,'message':prepared['message'],
            'confirmed':True,'modeling_source':prepared['modelingSource'],'verified_workflow':prepared['reference']}
        rejects(lambda:surface.command('public_program_task_draft',args,'provider',PROGRAM_ID))
        require(not (engine.core_root/'tasks'/task_id_for_request(bad)/'task.json').exists(),'PUBLIC_FORGERY_CREATED')
        def preview():
            return preview_original_program_workflow_task(engine,source_owner=port,selection=selected)
        view=preview()
        require(view==preview(),'WORKFLOW_EXACT_PREVIEW_REPEAT')
        require(view['state']=='ORIGINAL_PROGRAM_WORK_PREVIEW_READY' and view['candidateDigest']==prepared['candidateDigest']
                and view['source']==prepared['reference']['source'] and view['nativeSource']['sha256']==hashlib.sha256(raw.encode()).hexdigest(),
                'WORKFLOW_EXACT_NATIVE_PREVIEW')
        require(not any(view[k] for k in ('taskCreated','executionPerformed','executionAuthority','workCompleted','finalHumanAcceptanceProven'))
                and not any(k in view for k in ('modelingSource','message','output')),'WORKFLOW_PREVIEW_ONLY')
        request=view['requestId']
        task_path=engine.core_root/'tasks'/task_id_for_request(request)/'task.json'
        require(not task_path.exists(),'WORKFLOW_PREVIEW_CREATED_TASK')
        def confirm(v=view,request_id=request,confirmed=True):
            return prepare_confirmed_program_workflow_task(engine,source_owner=port,selection=selected,
                request_id=request_id,preview_digest=v['previewDigest'],confirmed=confirmed)
        rejects(lambda:confirm(confirmed=False),'u01_workflow_original_owner_required')
        rejects(lambda:confirm(request_id='workflow-wrong-request-01'),'u01_workflow_preview_changed')
        port.text=raw+' '
        rejects(confirm,'u01_workflow_preview_changed')
        port.text=raw
        port.context_epoch='changed-context'
        rejects(confirm,'u01_workflow_preview_changed')
        port.context_epoch='controlled-epoch'
        require(not task_path.exists(),'WORKFLOW_STALE_PREVIEW_CREATED_TASK')
        print('WORKFLOW_EXACT_NATIVE_PREVIEW_PASS',flush=True)
        draft=confirm()
        require(draft['state']=='READY_FOR_REVIEW' and not draft['executionPerformed'] and not draft['executionAuthority']
                and draft['requestId']==request and draft['candidateDigest']==view['candidateDigest'] and draft['reused'] is False,
                'ORIGINAL_TASK_PREPARATION')
        task=draft['taskId']
        candidates=[c for c in engine.task_detail(task)['action_candidates'] if c['operation']=='program.invoke']
        require(len(candidates)==1,'WORKFLOW_UNIQUE_ORIGINAL_CANDIDATE')
        candidate=candidates[0]['candidate_id']
        repeat=confirm()
        require(repeat['taskId']==task and repeat['reused'] is True,'IDENTICAL_REQUEST')
        port.context_epoch='changed-context'
        fresh=preview()
        require(fresh['requestId']==request and fresh['previewDigest']!=view['previewDigest'],'WORKFLOW_RECONNECT_PREVIEW')
        repeat=confirm(fresh)
        require(repeat['taskId']==task and repeat['reused'] is True,'WORKFLOW_RECONNECT_DUPLICATE')
        port.context_epoch='controlled-epoch'
        port.text=raw+' '
        rejects(confirm,'u01_workflow_preview_changed')
        port.text=raw
        print('WORKFLOW_CONFIRMED_DETERMINISTIC_TASK_PASS',flush=True)
        print('WORKFLOW_ORIGINAL_TASK_INPUT_PASS',flush=True)
        surface.command('review_task',{'action':'accept','accept_action_candidates':[candidate]},'task',task)
        plan=surface.command('tool_prepare',{'task_id':task},'action_candidate',candidate)
        approval=surface.command('tool_approve',{'decision':'approve'},'tool_plan',plan['plan_id'])
        done=surface.command('tool_execute',{'approval_id':approval['approval_id']},'tool_plan',plan['plan_id'])
        receipt=done['receipt']
        require(receipt['status']=='SUCCEEDED' and receipt['provider_id']==PROGRAM_ID,'NATIVE_EXECUTION')
        rid=receipt['receipt_id']
        def read(e,digest=prepared['candidateDigest'],tid=task):
            return read_original_program_workflow_result(e,workspace_id=area,task_id=tid,receipt_id=rid,expected_candidate_digest=digest)
        result=read(engine)
        require(result['reference']==prepared['reference'] and result['declaredInputBindingVerified'] and result['outputVerified'],'ORIGINAL_RESULT_BINDING')
        require(not any(result[k] for k in ('workCompleted','finalHumanAcceptanceProven','resultReuseProven','executionPerformed','executionAuthority')),'PREMATURE_ACCEPTANCE')
        doc=json.loads(result['output'])
        require(doc['files'][0]['text']==raw,'ASSET_EXACT_BYTES')
        require(json.loads(doc['files'][1]['text'])['objective']==11,'OPTIMAL_VALUE')
        require(result['reference']['source']['sha256']==hashlib.sha256(raw.encode()).hexdigest(),'ASSET_HASH')
        rejects(lambda:read(engine,'0'*64),'u01_workflow_result_work_changed')
        rejects(lambda:read(engine,tid='TASK-U01-other'),'u01_workflow_result_task_changed')
        print('WORKFLOW_APPROVED_REAL_ALLOCATION_PASS',flush=True)
        from runtime.program_workflow_input import inspect_saved_program_workflow_link
        from unittest.mock import patch
        def public_link(current):
            full=current.query('public_program_result',{'receipt_id':rid})
            link=full['workflow_link']
            require(full['data']['output']==result['output'] and full['output_digest']==result['outputDigest'],'WORKFLOW_PUBLIC_OUTPUT_CHANGED')
            require(link['state']=='ORIGINAL_WORKFLOW_RESULT_LINK_VERIFIED'
                    and link['agentWorkspaceId']==area and link['taskId']==task and link['receiptId']==rid
                    and link['outputDigest']==result['outputDigest'] and link['candidateDigest']==result['candidateDigest']
                    and link['projectRef']==prepared['reference']['projectRef'] and link['workRef']==prepared['reference']['workRef']
                    and link['source']['sha256']==prepared['reference']['source']['sha256']
                    and link['predecessors']==[],'WORKFLOW_PUBLIC_LINK_EXACT')
            require(not any(link[k] for k in ('currentMethodVerified','workCompleted','finalHumanAcceptanceProven','resultReuseProven','executionPerformed','executionAuthority')),'WORKFLOW_PUBLIC_LINK_AUTHORITY')
            require(not any(k in link for k in ('reference','output','parameters','message')) and 'text' not in link['source'],'WORKFLOW_PUBLIC_LINK_CONTENT')
            return link
        link=public_link(surface)
        with patch('runtime.program_workflow_input.inspect_saved_program_workflow_link',side_effect=AssertionError('METADATA_ONLY_LINK_READ')):
            meta=surface.query('public_program_result',{'receipt_id':rid,'metadata_only':True})
            require('workflow_link' not in meta and 'data' not in meta and meta['output_verified'] is True,'WORKFLOW_METADATA_ONLY_COMPAT')
        rejects(lambda:inspect_saved_program_workflow_link(engine,workspace_id=area,task_id=task,receipt_id=rid,output_digest='0'*64),'u01_workflow_result_task_changed')
        with patch('runtime.program_workflow_input.inspect_saved_program_workflow_link',side_effect=ValueError('u01_workflow_manifest_changed')):
            unavailable=surface.query('public_program_result',{'receipt_id':rid})
            require(unavailable['workflow_link']=={'state':'WORKFLOW_LINK_UNAVAILABLE'} and unavailable['data']['output']==result['output'],'WORKFLOW_UNAVAILABLE_LINK_OUTPUT_PRESERVED')
        print('WORKFLOW_PUBLIC_RESULT_LINK_PASS',flush=True)
        restarted=DailyDriverEngine(cfg)
        require(read(restarted)==result,'COLD_ORIGINAL_RESULT')
        cold=Surface(lambda kind,body:getattr(restarted.interaction,kind)(body))
        require(public_link(cold)==link,'WORKFLOW_COLD_PUBLIC_LINK')
        print('WORKFLOW_COLD_PUBLIC_LINK_PASS',flush=True)
        # Use the ordinary public Task route, not a forged lineage fixture.
        plain_args={k:v for k,v in args.items() if k!='verified_workflow'}
        plain_args['request_id']='ordinary-program-result-0001'
        # Saved results must be readable without reconnecting. New execution,
        # however, requires a freshly confirmed native connection after restart.
        cold.command('provider_switch',{'slot_id':'workflow_execution','provider_id':PROGRAM_ID},'provider',PROGRAM_ID)
        rejects(lambda:cold.command('public_program_task_draft',plain_args,'provider',PROGRAM_ID))
        require(not (restarted.core_root/'tasks'/task_id_for_request(plain_args['request_id'])/'task.json').exists(),'WORKFLOW_STALE_CONNECTION_CREATED_TASK')
        new_connection=cold.command('public_program_connect',{'confirmed':True},'provider',PROGRAM_ID)
        require(new_connection['connected'] is True and new_connection['connection_epoch']!=epoch,'WORKFLOW_FRESH_CONNECTION_REQUIRED')
        plain_args['connection_epoch']=new_connection['connection_epoch']
        normal=cold.command('public_program_task_draft',plain_args,'provider',PROGRAM_ID)
        require(normal['state']=='READY_FOR_REVIEW','ORDINARY_TASK_PREPARED')
        normal_task=normal['task_id']
        normal_candidates=[c for c in restarted.task_detail(normal_task)['action_candidates'] if c['operation']=='program.invoke']
        require(len(normal_candidates)==1,'ORDINARY_TASK_CANDIDATE')
        normal_candidate=normal_candidates[0]['candidate_id']
        cold.command('review_task',{'action':'accept','accept_action_candidates':[normal_candidate]},'task',normal_task)
        normal_plan=cold.command('tool_prepare',{'task_id':normal_task},'action_candidate',normal_candidate)
        normal_approval=cold.command('tool_approve',{'decision':'approve'},'tool_plan',normal_plan['plan_id'])
        normal_done=cold.command('tool_execute',{'approval_id':normal_approval['approval_id']},'tool_plan',normal_plan['plan_id'])
        require(normal_done['receipt']['status']=='SUCCEEDED','ORDINARY_PROGRAM_EXECUTION')
        normal_output=cold.query('public_program_result',{'receipt_id':normal_done['receipt']['receipt_id']})
        require(normal_output['output_verified'] is True and 'workflow_link' not in normal_output,'ORDINARY_RESULT_NO_FALSE_LINK')
        print('WORKFLOW_ORDINARY_RESULT_COMPAT_PASS',flush=True)
        print('WORKFLOW_COLD_RESULT_PASS',flush=True)
        print('WORKFLOW_ORIGINAL_PROGRAM_CHAIN_PASS',flush=True)

if __name__=='__main__':
    main()
