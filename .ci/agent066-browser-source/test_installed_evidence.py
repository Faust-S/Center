import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from installed_evidence import (SETUP_PIN, SETUP_REQUIRED, UPGRADE_REQUIRED, BROWSER_REQUIRED,
                                BROWSER_STATES, clean_result, upgrade_result, lock_ok,
                                CLEAN_CHECKPOINTS, ROLLBACK_CHECKPOINTS, MANUAL_GUI_STAGES,
                                clean_setup_diagnostics, diagnostic_status, preview_dom_diagnostics,
                                PREVIEW_DOM_STATES, PREVIEW_DOM_CONTROLS, navigation_http_diagnostics,
                                guest_observations,GUEST_UIA_STATES,GUEST_HWND_STATES,GUEST_DOM_STATES,
                                GUEST_VALUE_STATES,GUEST_EDIT_STATES,GUEST_SELECTION_STATES,GUEST_TAB_SWITCH_STATES,GUEST_TAB_DISPATCH_STATES,GUEST_SCROLL_STATES,browser_flow_diagnostics,
                                GUEST_PHASE_STEP_STATES,GUEST_TAB_COUNT_STATES,GUEST_POPUP_PROPOSAL_STATES,GUEST_BROWSER_ERROR_STATES,GUEST_DOWNLOAD_STATES)

OLD, OT, NEW, NT, OH, NH = 'a'*40, 'b'*40, 'c'*40, 'd'*40, 'e'*64, 'f'*64

class EvidenceTests(unittest.TestCase):
    def clean(self):
        return {'status':'PRIVATE_NATIVE_WINDOW_CORE_REPAIR_UNINSTALL_PASS', 'version':'0.6.6',
                'source_commit':NEW, 'source_tree':NT, 'setup_core_commit':SETUP_PIN, 'setup_sha256':NH,
                'private_artifacts_uploaded_to_public':False, **dict.fromkeys(SETUP_REQUIRED,True)}

    def upgrade(self):
        return {'schema':'IWXA_AGENT066_REBUILT_SOURCE_UPGRADE/1','status':'PASS',
                'baseline_kind':'REBUILT_FROM_FROZEN_SOURCE', 'old_source':OLD,'old_tree':OT,
                'new_source':NEW,'new_tree':NT,'old_setup_sha256':OH,'new_setup_sha256':NH,
                'preserved_storage_roots':4, **dict.fromkeys(UPGRADE_REQUIRED,True),
                'new_install_witness':{**BROWSER_STATES,**dict.fromkeys(BROWSER_REQUIRED,True)}}

    def test_clean_exact(self):
        self.assertTrue(clean_result(self.clean(),NEW,NT,NH))

    def test_clean_each_flag_and_pin(self):
        for key in self.clean():
            for invalid in (None,1,'NOT_RUN'):
                with self.subTest(key=key,invalid=invalid):
                    self.assertFalse(clean_result({**self.clean(),key:invalid},NEW,NT,NH))

    def test_upgrade_exact(self):
        self.assertTrue(upgrade_result(self.upgrade(),OLD,OT,NEW,NT,OH,NH))

    def test_upgrade_each_field(self):
        for key in self.upgrade():
            for invalid in (None,1,'NOT_RUN'):
                with self.subTest(key=key,invalid=invalid):
                    self.assertFalse(upgrade_result({**self.upgrade(),key:invalid},OLD,OT,NEW,NT,OH,NH))

    def test_browser_each_field(self):
        for key in self.upgrade()['new_install_witness']:
            for invalid in (None,1,'NOT_RUN'):
                with self.subTest(key=key,invalid=invalid):
                    r=self.upgrade(); r['new_install_witness'][key]=invalid
                    self.assertFalse(upgrade_result(r,OLD,OT,NEW,NT,OH,NH))

    def test_reused_hash(self):
        self.assertFalse(upgrade_result(self.upgrade(),OLD,OT,NEW,NT,OH,OH))

    def test_no_mock_or_gui_only_claim(self):
        r=self.upgrade(); r['new_install_witness']['browser_action_review_surface']='GUI_ONLY'
        self.assertFalse(upgrade_result(r,OLD,OT,NEW,NT,OH,NH))

    def test_api_only_review_does_not_qualify_complete_gui(self):
        r=self.upgrade()
        del r['new_install_witness']['browser_action_review_gui']
        self.assertFalse(upgrade_result(r,OLD,OT,NEW,NT,OH,NH))
        r=self.upgrade()
        r['new_install_witness']['browser_action_execution_gui']=False
        self.assertFalse(upgrade_result(r,OLD,OT,NEW,NT,OH,NH))

    def test_lock_exact_and_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'lock.json'; raw=b'{"version":"0.6.6","packages":{"":{"version":"0.6.6"}}}'
            p.write_bytes(raw); blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            self.assertTrue(lock_ok(p,blob,'0.6.6'))
            self.assertFalse(lock_ok(p,blob,'0.6.5'))
            p.write_bytes(raw+b' '); self.assertFalse(lock_ok(p,blob,'0.6.6'))
            p.unlink(); self.assertFalse(lock_ok(p,blob,'0.6.6'))

class CleanDiagnosticTests(unittest.TestCase):
    def create(self, base, phase, sequence, limit=None):
        logs=base/'logs'; logs.mkdir()
        (logs/'clean-setup-phase.status').write_bytes(phase.encode('ascii'))
        root=base/('temporary-rollback-fixture' if phase.startswith('ROLLBACK') else 'temporary-installed-fixture')
        root.mkdir()
        for _,filename,status in sequence[:limit]:
            (root/filename).write_text(json.dumps({'status':status,'private_value':'never copy'}),encoding='utf-8')
        return root

    def test_first_incomplete_checkpoint_for_every_owner_stage(self):
        for phase,sequence in (('LOCAL_ACCEPTANCE',CLEAN_CHECKPOINTS),('ROLLBACK',ROLLBACK_CHECKPOINTS)):
            for index,(checkpoint,filename,_) in enumerate(sequence):
                with self.subTest(phase=phase,checkpoint=checkpoint), tempfile.TemporaryDirectory() as d:
                    out=Path(d); root=self.create(out,phase,sequence,index)
                    actual=clean_setup_diagnostics(out)
                    self.assertEqual(actual,{'SETUP_CLEAN_LAST_ATTEMPTED_PHASE':phase,
                                     'SETUP_CLEAN_UNCONFIRMED_CHECKPOINT':checkpoint,
                                     'SETUP_CLEAN_CHECKPOINT_STATE':'MISSING'})
                    (root/filename).write_text('{"status":"FAIL","reason":"private content"}')
                    self.assertEqual(clean_setup_diagnostics(out)['SETUP_CLEAN_CHECKPOINT_STATE'],'UNCONFIRMED')

    def test_full_status_chain_is_not_acceptance(self):
        for phase,sequence in (('LOCAL_ACCEPTANCE_READBACK',CLEAN_CHECKPOINTS),('ROLLBACK_READBACK',ROLLBACK_CHECKPOINTS)):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as d:
                out=Path(d); self.create(out,phase,sequence)
                self.assertEqual(clean_setup_diagnostics(out),{'SETUP_CLEAN_LAST_ATTEMPTED_PHASE':phase,
                                 'SETUP_CLEAN_UNCONFIRMED_CHECKPOINT':'OWNER_POSTCONDITIONS',
                                 'SETUP_CLEAN_CHECKPOINT_STATE':'UNCONFIRMED'})

    def test_invalid_duplicate_and_encoded_receipts(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'receipt.json'
            p.write_bytes('{"status":"PASS"}'.encode('utf-16'))
            self.assertEqual(diagnostic_status(p,'PASS'),'REPORTED')
            for raw in (b'{"status":"FAIL","status":"PASS"}',b'{"status":true}',b'[]',b'\xff',b''):
                p.write_bytes(raw); self.assertEqual(diagnostic_status(p,'PASS'),'INVALID')
            p.write_bytes(b'x'*2_000_001)
            self.assertEqual(diagnostic_status(p,'PASS'),'INVALID')

    def test_unknown_phase_or_later_receipt_cannot_leak_or_skip(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d); root=self.create(out,'LOCAL_ACCEPTANCE',CLEAN_CHECKPOINTS)
            (out/'logs'/'clean-setup-phase.status').write_bytes(b'PRIVATE_PATH')
            (root/'identity.json').unlink()
            self.assertEqual(clean_setup_diagnostics(out),{'SETUP_CLEAN_LAST_ATTEMPTED_PHASE':'UNAVAILABLE',
                             'SETUP_CLEAN_UNCONFIRMED_CHECKPOINT':'INSPECTION','SETUP_CLEAN_CHECKPOINT_STATE':'MISSING'})

    def test_final_receipt_and_all_new_manual_stages(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d); self.create(out,'FINAL_RECEIPT',())
            self.assertEqual(clean_setup_diagnostics(out),{'SETUP_CLEAN_LAST_ATTEMPTED_PHASE':'FINAL_RECEIPT',
                             'SETUP_CLEAN_UNCONFIRMED_CHECKPOINT':'FINAL_RECEIPT','SETUP_CLEAN_CHECKPOINT_STATE':'UNCONFIRMED'})
        self.assertTrue(set('open_native_'+kind for kind in ('error','profile','create','shell','layout','state'))<=set(MANUAL_GUI_STAGES))
        self.assertTrue({'open_preview_control','open_preview_readback',
                         'open_preview_missing','open_preview_disabled','open_preview_offscreen','open_preview_ambiguous','open_preview_invalid','open_preview_bootstrap','open_preview_session','open_preview_render','open_preview_activate','open_preview_foreground','open_preview_ready'} <= set(MANUAL_GUI_STAGES))
        self.assertTrue({'open_preview_readback_expanded','open_preview_readback_collapsed','open_preview_readback_pane_offscreen','open_preview_readback_ready','open_preview_readback_disabled','open_preview_readback_unobserved'} <= set(MANUAL_GUI_STAGES))
        self.assertEqual(len(MANUAL_GUI_STAGES),len(set(MANUAL_GUI_STAGES)))

    def test_owner_repair_error_projection(self):
        for phase, sequence, checkpoint in (
            ('LOCAL_ACCEPTANCE', CLEAN_CHECKPOINTS, 'REPAIR'),
            ('ROLLBACK', ROLLBACK_CHECKPOINTS, 'ROLLBACK_REPAIR'),
        ):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as d:
                out=Path(d); root=self.create(out,phase,sequence)
                p=root/'repair.json'
                p.write_text(json.dumps({'status':'ERROR','reason':'SETUP_UNOWNED_FILE_PRESENT',
                    'unownedCategory':'WEBVIEW2_PROFILE','path':'private-user-file'}))
                self.assertEqual(clean_setup_diagnostics(out),{
                    'SETUP_CLEAN_LAST_ATTEMPTED_PHASE':phase,
                    'SETUP_CLEAN_UNCONFIRMED_CHECKPOINT':checkpoint,
                    'SETUP_CLEAN_CHECKPOINT_STATE':'UNCONFIRMED',
                    'SETUP_CLEAN_OWNER_FAILURE_CODE':'SETUP_UNOWNED_FILE_PRESENT',
                    'SETUP_CLEAN_UNOWNED_CATEGORY':'WEBVIEW2_PROFILE'})
                for reason in ('SETUP_APP_STILL_RUNNING','SETUP_REPAIR_BLOCKED_APPLICATION_RUNNING',
                               'SETUP_OWNED_FILES_MISSING'):
                    p.write_text(json.dumps({'status':'ERROR','reason':reason,
                        'unownedCategory':'WEBVIEW2_PROFILE'}))
                    self.assertEqual(clean_setup_diagnostics(out)['SETUP_CLEAN_OWNER_FAILURE_CODE'],reason)
                    self.assertNotIn('SETUP_CLEAN_UNOWNED_CATEGORY',clean_setup_diagnostics(out))

    def test_unknown_owner_values_never_cross_boundary(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d); root=self.create(out,'LOCAL_ACCEPTANCE',CLEAN_CHECKPOINTS)
            p=root/'repair.json'
            for reason in (None, [], {}, 42, 'SETUP_REPAIR_BLOCKED_PRIVATE_PATH', 'private exception',
                           'SETUP_UNOWNED_FILE_PRESENT\nSECRET=YES'):
                p.write_text(json.dumps({'status':'ERROR','reason':reason,'unownedCategory':'PRIVATE'}))
                self.assertEqual(clean_setup_diagnostics(out)['SETUP_CLEAN_OWNER_FAILURE_CODE'],'OTHER')
                self.assertNotIn('SETUP_CLEAN_UNOWNED_CATEGORY',clean_setup_diagnostics(out))
            for category in (None, [], {}, 'private path', 'WEBVIEW2_PROFILE\nSECRET=YES'):
                p.write_text(json.dumps({'status':'ERROR','reason':'SETUP_UNOWNED_FILE_PRESENT',
                                         'unownedCategory':category}))
                self.assertEqual(clean_setup_diagnostics(out)['SETUP_CLEAN_OWNER_FAILURE_CODE'],
                                 'SETUP_UNOWNED_FILE_PRESENT')
                self.assertNotIn('SETUP_CLEAN_UNOWNED_CATEGORY',clean_setup_diagnostics(out))
            p.write_text('{"status":"ERROR","reason":"SETUP_APP_STILL_RUNNING","reason":"private"}')
            self.assertEqual(clean_setup_diagnostics(out)['SETUP_CLEAN_CHECKPOINT_STATE'],'INVALID')
            self.assertNotIn('SETUP_CLEAN_OWNER_FAILURE_CODE',clean_setup_diagnostics(out))
            p.write_text('{"status":"FAIL","reason":"SETUP_APP_STILL_RUNNING"}')
            self.assertNotIn('SETUP_CLEAN_OWNER_FAILURE_CODE',clean_setup_diagnostics(out))
            (root/'installed-witness.json').unlink()
            p.write_text('{"status":"ERROR","reason":"SETUP_APP_STILL_RUNNING"}')
            self.assertEqual(clean_setup_diagnostics(out)['SETUP_CLEAN_UNCONFIRMED_CHECKPOINT'],'RUNTIME_WITNESS')
            self.assertNotIn('SETUP_CLEAN_OWNER_FAILURE_CODE',clean_setup_diagnostics(out))

    def test_qwen_owner_failure_projection(self):
        from installed_evidence import QWEN_FAILURE_CODES, QWEN_OPERATIONS, QWEN_CHECKPOINTS
        with tempfile.TemporaryDirectory() as d:
            out=Path(d); root=self.create(out,'LOCAL_ACCEPTANCE',CLEAN_CHECKPOINTS)
            p=root/'installed-witness.json'
            base={'status':'FAIL','phase':'QWEN_EXECUTE','private_value':'never copy'}
            expected={'SETUP_CLEAN_LAST_ATTEMPTED_PHASE':'LOCAL_ACCEPTANCE',
                      'SETUP_CLEAN_UNCONFIRMED_CHECKPOINT':'RUNTIME_WITNESS',
                      'SETUP_CLEAN_CHECKPOINT_STATE':'UNCONFIRMED'}
            for field,key,allowed in (
                ('failure_code','SETUP_WITNESS_FAILURE_CODE',QWEN_FAILURE_CODES),
                ('last_operation','SETUP_WITNESS_OPERATION',QWEN_OPERATIONS),
                ('last_checkpoint','SETUP_WITNESS_CHECKPOINT',QWEN_CHECKPOINTS),
            ):
                for value in sorted(allowed):
                    p.write_text(json.dumps({**base,field:value}))
                    self.assertEqual(clean_setup_diagnostics(out),{**expected,key:value})
                for invalid in (None,True,42,[],{},'PRIVATE_PATH','MODEL_TIMED_OUT\nSECRET=YES'):
                    p.write_text(json.dumps({**base,field:invalid}))
                    self.assertEqual(clean_setup_diagnostics(out),expected)
            p.write_text(json.dumps({**base,'failure_code':'MODEL_TIMED_OUT',
                'last_operation':'MODEL_TRY','last_checkpoint':'AGENT_REAL_QWEN_MODEL_ACTIVE_READY'}))
            self.assertEqual(clean_setup_diagnostics(out),{**expected,
                'SETUP_WITNESS_FAILURE_CODE':'MODEL_TIMED_OUT',
                'SETUP_WITNESS_OPERATION':'MODEL_TRY',
                'SETUP_WITNESS_CHECKPOINT':'AGENT_REAL_QWEN_MODEL_ACTIVE_READY'})
            (root/'identity.json').unlink()
            self.assertEqual(clean_setup_diagnostics(out)['SETUP_CLEAN_UNCONFIRMED_CHECKPOINT'],'INSPECTION')
            self.assertNotIn('SETUP_WITNESS_FAILURE_CODE',clean_setup_diagnostics(out))

    def test_qwen_projection_rejects_non_failure_wrong_phase_and_invalid_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d); root=self.create(out,'LOCAL_ACCEPTANCE',CLEAN_CHECKPOINTS)
            p=root/'installed-witness.json'
            for value in ({'status':'PASS','phase':'QWEN_EXECUTE'},
                          {'status':'ERROR','phase':'QWEN_EXECUTE'},
                          {'status':'FAIL','phase':'MODELING_EXECUTE'},
                          {'status':'FAIL','phase':[]},
                          {'status':'FAIL','phase':'QWEN_EXECUTE\nPRIVATE'}):
                p.write_text(json.dumps({**value,'failure_code':'INFERENCE','last_operation':'MODEL_TRY',
                    'last_checkpoint':'NONE_OBSERVED'}))
                self.assertFalse(any(k.startswith('SETUP_WITNESS_') for k in clean_setup_diagnostics(out)))
            p.write_text('{"status":"FAIL","phase":"QWEN_EXECUTE","failure_code":"INFERENCE","failure_code":"HTTP_500"}')
            self.assertEqual(clean_setup_diagnostics(out)['SETUP_CLEAN_CHECKPOINT_STATE'],'INVALID')
            self.assertNotIn('SETUP_WITNESS_FAILURE_CODE',clean_setup_diagnostics(out))

    def test_preview_dom_diagnostic_is_exact_and_bounded(self):
        for state in PREVIEW_DOM_STATES:
            self.assertEqual(preview_dom_diagnostics('AGENT066_PREVIEW_DOM_STATE='+state),{'PREVIEW_DOM_STATE':state})
        for control in PREVIEW_DOM_CONTROLS:
            self.assertEqual(preview_dom_diagnostics('AGENT066_PREVIEW_DOM_BROWSER_CONTROL='+control),
                             {'PREVIEW_DOM_BROWSER_CONTROL':control})
        for bad in ('private','PANE_VISIBLE\nAGENT066_PREVIEW_DOM_STATE=PANE_VISIBLE','PANE_VISIBLE '):
            self.assertEqual(preview_dom_diagnostics('AGENT066_PREVIEW_DOM_STATE='+bad),{})
        self.assertEqual(preview_dom_diagnostics('prefix AGENT066_PREVIEW_DOM_STATE=PANE_VISIBLE'),{})

    def test_navigation_stage_and_http_projection(self):
        self.assertTrue({'popup_cancel_request','popup_cancel_proposal','popup_cancel_click','popup_cancel_gone','popup_cancel_count','popup_cancel_page','popup_accept_request','popup_accept_proposal','popup_accept_click','popup_accept_count','popup_new_selected','popup_close_first','popup_close_first_count','popup_close_second','popup_close_second_count','popup_last_close_disabled','popup_page','popup_covered','popup_address','reopen_close','reopen_absent','reopen_open','reopen_initial_tab','reopen_empty','reopen_final_close','reopen_final_absent'} <= set(MANUAL_GUI_STAGES))
        self.assertTrue({'navigation_initial_covered','navigation_link_covered','navigation_back_covered','navigation_forward_covered','navigation_reload_covered'} <= set(MANUAL_GUI_STAGES))
        self.assertTrue({'navigation_address_control','navigation_address_focus','navigation_address_input','navigation_address_readback','navigation_go','navigation_initial_page','navigation_initial_address','navigation_link','navigation_link_page','navigation_link_address','navigation_back','navigation_back_page','navigation_back_address','navigation_forward','navigation_forward_page','navigation_forward_address','navigation_reload','navigation_reload_page','navigation_reload_address','navigation_return'} <= set(MANUAL_GUI_STAGES))
        for page in ('A','B','POPUP','FORM_A','FORM_B','FORM_AI','REJECTED_POST'):
            for value in ('NONE','ONCE','MULTIPLE'):
                self.assertEqual(navigation_http_diagnostics('AGENT066_NAVIGATION_HTTP_'+page+'='+value),
                                 {'NAVIGATION_HTTP_'+page:value})
        for invalid in ('private','ONCE ','1','ONCE\nAGENT066_NAVIGATION_HTTP_A=ONCE'):
            self.assertEqual(navigation_http_diagnostics('AGENT066_NAVIGATION_HTTP_A='+invalid),{})
        self.assertEqual(navigation_http_diagnostics('prefix AGENT066_NAVIGATION_HTTP_A=ONCE'),{})

    def test_guest_observations_are_bounded_and_independent(self):
        self.assertTrue({'tab_first_edit','tab_create','tab_count','tab_new_selected','tab_new_address_empty','tab_new_navigate','tab_new_value_empty','tab_second_edit','tab_select_first','tab_first_value','tab_select_second','tab_second_value','form_second_submit','form_second_accepted','form_select_first','form_first_value','form_first_submit','form_first_accepted','form_return'} <= set(MANUAL_GUI_STAGES))
        for kind, allowed in [('UIA',GUEST_UIA_STATES),('HWND',GUEST_HWND_STATES),('DOM',GUEST_DOM_STATES),('VALUE',GUEST_VALUE_STATES),
                              ('EDIT',GUEST_EDIT_STATES),('SELECTION',GUEST_SELECTION_STATES),
                              ('TAB_SWITCH',GUEST_TAB_SWITCH_STATES),('TAB_DISPATCH',GUEST_TAB_DISPATCH_STATES),('SCROLL',GUEST_SCROLL_STATES),
                              ('PHASE_STEP',GUEST_PHASE_STEP_STATES),('TAB_COUNT',GUEST_TAB_COUNT_STATES),('POPUP_PROPOSAL',GUEST_POPUP_PROPOSAL_STATES),('BROWSER_ERROR',GUEST_BROWSER_ERROR_STATES),('DOWNLOAD',GUEST_DOWNLOAD_STATES)]:
            prefix='AGENT066_GUEST_'+kind+'='
            for value in allowed:
                row=prefix+value
                self.assertEqual(guest_observations(row),{'GUEST_'+kind:value})
                self.assertEqual(guest_observations(row+'\n'+row),{})
            self.assertEqual(guest_observations(prefix+'private'),{})
            self.assertEqual(guest_observations('prefix '+prefix+'NOT_OBSERVED'),{})
        self.assertEqual(guest_observations('AGENT066_GUEST_UIA=NO_MATCH\nAGENT066_GUEST_HWND=OWNED_SLOT_CHILD\nAGENT066_GUEST_DOM=VISIBLE'),
                         {'GUEST_UIA':'NO_MATCH','GUEST_HWND':'OWNED_SLOT_CHILD','GUEST_DOM':'VISIBLE'})

    def test_all_current_browser_action_and_upload_checkpoints_survive_projection(self):
        cases = {
            'FILES': ['UPLOAD_PICKER','UPLOAD_DIALOG','UPLOAD_FILENAME_FOCUS','UPLOAD_FILENAME_VALUE','UPLOAD_FILENAME_READBACK','UPLOAD_CONFIRM','UPLOAD_DIALOG_CLOSE','UPLOAD_RETURN_GUEST','UPLOAD_SUBMIT','UPLOAD_READBACK'],
            'ACTIONS': ['ACTION_TASK','ACTION_TASK_SELECT','ACTION_TASK_RESULT','ACTION_REVIEW_OPEN','ACTION_REVIEW_DIALOG','ACTION_REVIEW_ACCEPT','ACTION_REVIEW_ACCEPT_READBACK','ACTION_REVIEW_CANDIDATE','ACTION_REVIEW_SAVE','ACTION_PREPARE','ACTION_PLAN_SELECT','ACTION_PLAN_CONFIRM','ACTION_PLAN_APPROVE','ACTION_PLAN_EXECUTE'],
        }
        for scope, checkpoints in cases.items():
            prefix = 'AGENT066_GUEST_' + scope + '_PHASE_STEP='
            for checkpoint in checkpoints:
                row = prefix + checkpoint
                self.assertEqual(guest_observations(row), {'GUEST_' + scope + '_PHASE_STEP':checkpoint})
                self.assertEqual(guest_observations(row + '\n' + row), {})
            self.assertEqual(guest_observations(prefix + 'arbitrary private content'), {})

    def test_file_failure_evidence_is_bounded_and_files_scoped(self):
        for name, values in (
            ('HTTP_DOWNLOAD',('ZERO','ONE','TWO','THREE','MORE','UNKNOWN')),
            ('DOWNLOAD_DESTINATION',('ABSENT','EXPECTED','OTHER','UNOBSERVED')),
        ):
            for value in values:
                row = 'AGENT066_GUEST_FILES_' + name + '=' + value
                self.assertEqual(guest_observations(row), {'GUEST_FILES_'+name:value})
                self.assertEqual(guest_observations(row+'\n'+row), {})
            self.assertEqual(guest_observations('AGENT066_GUEST_FILES_'+name+'=private'), {})
            self.assertEqual(guest_observations('AGENT066_GUEST_ACTIONS_'+name+'='+values[0]), {})

    def test_guest_scope_and_diagnostic_flow_projection(self):
        for scope in ('SNAPSHOT','FILES','ACTIONS'):
            row='AGENT066_GUEST_'+scope+'_SCROLL=CONFIRMED'
            self.assertEqual(guest_observations(row),{'GUEST_'+scope+'_SCROLL':'CONFIRMED'})
            self.assertEqual(guest_observations(row+'\n'+row),{})
        self.assertEqual(guest_observations('AGENT066_GUEST_PRIVATE_SCROLL=CONFIRMED'),{})
        allowed={'INSTALLED_BROWSER_MANUAL_GUI_FAILED_POPUP'}
        raw=('AGENT066_BROWSER_FLOW_MANUAL=FAIL\n'
             'AGENT066_BROWSER_FLOW_MANUAL_FAILURE=INSTALLED_BROWSER_MANUAL_GUI_FAILED_POPUP\n'
             'AGENT066_BROWSER_FLOW_SNAPSHOT=PASS\nAGENT066_BROWSER_FLOW_FILES=NOT_RUN')
        self.assertEqual(browser_flow_diagnostics(raw,allowed),
                         {'BROWSER_FLOW_MANUAL':'FAIL','BROWSER_FLOW_MANUAL_FAILURE':'INSTALLED_BROWSER_MANUAL_GUI_FAILED_POPUP',
                          'BROWSER_FLOW_SNAPSHOT':'PASS','BROWSER_FLOW_FILES':'NOT_RUN'})
        for raw in ('AGENT066_BROWSER_FLOW_MANUAL=private',
                    'AGENT066_BROWSER_FLOW_MANUAL=PASS\nAGENT066_BROWSER_FLOW_MANUAL=PASS',
                    'AGENT066_BROWSER_FLOW_MANUAL_FAILURE=INSTALLED_BROWSER_MANUAL_GUI_FAILED_POPUP'):
            self.assertEqual(browser_flow_diagnostics(raw,allowed),{})
        self.assertEqual(browser_flow_diagnostics('AGENT066_BROWSER_FLOW_MANUAL=FAIL\nAGENT066_BROWSER_FLOW_MANUAL_FAILURE=private',allowed),
                         {'BROWSER_FLOW_MANUAL':'FAIL'})

if __name__=='__main__': unittest.main()
