import contextlib
import io
import json
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import admit
import run
from test_firewall_scope import ScopeTests
from test_windows_manifest import ManifestTests


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.parent='a'*40
        self.head='b'*40
        ref=admit.PREFIX+self.parent
        self.env={'GITHUB_REPOSITORY':'Faust-S/Center','GITHUB_EVENT_NAME':'push','GITHUB_REF':ref,'GITHUB_SHA':self.head,'PRIVATE_PIN':admit.PIN,'PRIVATE_TREE':admit.TREE}
        self.event={'created':False,'deleted':False,'forced':False,'ref':ref,'before':self.parent,'after':self.head}
        self.git={'rev-parse':self.head,'rev-list':self.head+' '+self.parent,'diff-tree':'A\t'+admit.REQUEST,'ls-tree':'100644 blob x\t'+admit.REQUEST}
        self.rows={admit.PREPARED:admit.EXPECTED,admit.REQUEST:admit.EXPECTED|{'workflow':admit.WORKFLOW,'prepared_sha':self.parent}}
        self.addCleanup(patch.stopall)
        patch.object(admit,'git',side_effect=lambda *args:self.git[args[0]]).start()
        patch.object(admit,'read_json',side_effect=lambda path:self.rows[path]).start()
    def test_exact_request(self):
        self.assertEqual(admit.admit(self.env,self.event),self.head)
    def test_creation_force_and_wrong_event_denied(self):
        for key in ('created','deleted','forced'):
            with self.subTest(key=key),self.assertRaises(ValueError):admit.admit(self.env,self.event|{key:True})
        with self.assertRaises(ValueError):admit.admit(self.env|{'GITHUB_EVENT_NAME':'workflow_dispatch'},self.event)
    def test_parent_diff_pin_denied(self):
        for key,value in [('PRIVATE_PIN','c'*40),('PRIVATE_TREE','c'*40),('GITHUB_REF',admit.PREFIX+'c'*40)]:
            with self.subTest(key=key),self.assertRaises(ValueError):admit.admit(self.env|{key:value},self.event)
        self.git['diff-tree']+='\nM\t.github/workflows/agent-privacy-native.yml'
        with self.assertRaises(ValueError):admit.admit(self.env,self.event)
    def test_non_regular_request_denied(self):
        self.git['ls-tree']='120000 blob x\t'+admit.REQUEST
        with self.assertRaises(ValueError):admit.admit(self.env,self.event)
    def test_extra_request_fields_denied(self):
        self.rows[admit.REQUEST]=self.rows[admit.REQUEST]|{'token':'x'}
        with self.assertRaises(ValueError):admit.admit(self.env,self.event)


class ReceiptTests(unittest.TestCase):
    def row(self):
        return {'qualification':'FIXTURE_ONLY_NOT_FULL_NETWORK_COVERAGE',
                'startup':{'direct':{'status':'PASS','reason':'OK','exit_code':'00000000'},
                           'cargo':{'status':'NOT_RUN','reason':'NOT_RUN','exit_code':'UNAVAILABLE'},
                           'selected':'DIRECT'},
                'cases':[{'scheme':scheme,'mode':mode,'status':'PASS','stage':'OBSERVE',
                          'exit_code':'00000000','private':'never_print'} for scheme,mode in run.CASES]}
    def test_only_fixed_labels(self):
        out=io.StringIO()
        with contextlib.redirect_stdout(out):self.assertTrue(run.receipt_summary(json.dumps(self.row())))
        self.assertNotIn('never_print',out.getvalue())
        self.assertEqual(out.getvalue().count('=PASS'),5)
    def test_incomplete_or_wrong_result_rejected(self):
        for rows in ([], self.row()['cases'][::-1], self.row()['cases']+[{}]):
            with self.subTest(rows=rows),self.assertRaises(ValueError):run.receipt_summary(json.dumps(self.row()|{'cases':rows}))
    def test_failure_not_promoted(self):
        row=self.row();row['cases'][2].update(status='FAIL',reason='AUTH_HANDLER_FAILED')
        with contextlib.redirect_stdout(io.StringIO()):self.assertFalse(run.receipt_summary(json.dumps(row)))

    def test_native_diagnostics_are_fixed_and_complete(self):
        row=self.row()
        row['cases'][0].update(status='FAIL',stage='WEBVIEW_CREATE',reason='NATIVE_EXIT',exit_code='C0000135')
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertFalse(run.receipt_summary(json.dumps(row)))
        self.assertIn('NATIVE_HTTP_PAGE_STAGE=WEBVIEW_CREATE',out.getvalue())
        self.assertIn('NATIVE_HTTP_PAGE_REASON=NATIVE_EXIT',out.getvalue())
        self.assertIn('NATIVE_HTTP_PAGE_EXIT_CODE=C0000135',out.getvalue())
        self.assertNotIn('never_print',out.getvalue())

    def test_native_diagnostic_unknown_or_unconfirmed_pass_rejected(self):
        for changed in ({'stage':'private text'},{'status':'FAIL','reason':'private text'},
                        {'stage':'WINDOW_CREATE'},{'status':'FAIL'},{'reason':'NATIVE_EXIT'}):
            row=self.row();row['cases'][3].update(changed)
            out=io.StringIO()
            with self.subTest(changed=changed),contextlib.redirect_stdout(out),self.assertRaises(ValueError):
                run.receipt_summary(json.dumps(row))
            self.assertEqual(out.getvalue(),'')
    def test_cargo_startup_retry_preserves_both_results(self):
        row=self.row()
        row['startup']={'direct':{'status':'FAIL','reason':'EXIT','exit_code':'C0000135'},
                        'cargo':{'status':'PASS','reason':'OK','exit_code':'00000000'},
                        'selected':'CARGO'}
        out=io.StringIO()
        with contextlib.redirect_stdout(out):self.assertTrue(run.receipt_summary(json.dumps(row)))
        self.assertIn('NATIVE_STARTUP_SELECTED=CARGO',out.getvalue())
        self.assertIn('NATIVE_STARTUP_DIRECT_EXIT_CODE=C0000135',out.getvalue())

    def test_failed_startup_blocks_every_native_case(self):
        row=self.row()
        row['startup']['direct'].update(status='FAIL',reason='EXIT',exit_code='C0000135')
        row['startup']['selected']='NONE'
        for case in row['cases']:
            case.update(status='FAIL',reason='STARTUP_BLOCKED',stage='UNKNOWN',exit_code='UNAVAILABLE')
        out=io.StringIO()
        with contextlib.redirect_stdout(out):self.assertFalse(run.receipt_summary(json.dumps(row)))
        for scheme,mode in run.CASES:
            self.assertIn('NATIVE_'+scheme.upper()+'_'+mode.upper()+'=NOT_RUN',out.getvalue())
        row['cases'][0].update(status='PASS')
        with contextlib.redirect_stdout(io.StringIO()),self.assertRaises(ValueError):
            run.receipt_summary(json.dumps(row))

    def test_invalid_startup_and_exit_codes_rejected_before_output(self):
        for changes in ({'status':'PASS','exit_code':'DEADBEEF'}, {'reason':'secret'},
                        {'exit_code':'private path'}, {'status':'NOT_RUN'}):
            row=self.row();row['startup']['direct'].update(changes)
            out=io.StringIO()
            with self.subTest(changes=changes),contextlib.redirect_stdout(out),self.assertRaises(ValueError):
                run.receipt_summary(json.dumps(row))
            self.assertEqual(out.getvalue(),'')
        row=self.row();row['cases'][0]['exit_code']='private'
        with contextlib.redirect_stdout(io.StringIO()),self.assertRaises(ValueError):
            run.receipt_summary(json.dumps(row))

    def test_cargo_paths_stay_inside_build_target(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);target=root/'target';debug=target/'debug';deps=debug/'deps';lib=debug/'build'/'out'
            deps.mkdir(parents=True);lib.mkdir(parents=True)
            outside=root/'outside';outside.mkdir()
            raw=json.dumps({'reason':'build-script-executed','linked_paths':[
                'native='+str(lib),str(lib),'native='+str(outside),'relative',
                str(target/'missing'),None]}).encode()
            self.assertEqual(run.cargo_runtime_paths(raw,target),
                             [str(debug.resolve()),str(deps.resolve()),str(lib.resolve())])

    def test_receipt_error_category_is_fixed(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'receipt.json'
            row=self.row()
            invalid=self.row()
            invalid['cases'][1]['stage']='private path'
            for data, label in (('', 'EMPTY'),('private invalid JSON','JSON'),
                                ('{}','ENVELOPE'),(json.dumps(row|{'startup':{}}),'STARTUP_SCHEMA'),
                                (json.dumps(row|{'cases':[]}),'CASE_COUNT'),
                                (json.dumps(invalid),'CASE_02_SCHEMA'),
                                ('{"qualification":"x","qualification":"y"}','JSON')):
                path.write_text(data,encoding='utf-8-sig')
                out=io.StringIO()
                with self.subTest(label=label),contextlib.redirect_stdout(out):
                    self.assertFalse(run.summarize_native_receipt(path))
                self.assertEqual(out.getvalue(),'NATIVE_RECEIPT_'+label+'=FAIL\n')
            path.unlink()
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertFalse(run.summarize_native_receipt(path))
            self.assertEqual(out.getvalue(),'NATIVE_RECEIPT_READ=FAIL\n')

    def test_failed_cleanup_blocks_later_cases(self):
        row=self.row()
        row['cases'][1].update(status='FAIL',reason='PROFILE_CLEANUP_FAILED')
        for case in row['cases'][2:]:
            case.update(status='FAIL',reason='PRIOR_FIXTURE_FAILED',stage='UNKNOWN',exit_code='UNAVAILABLE')
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertFalse(run.receipt_summary(json.dumps(row)))
        self.assertIn('NATIVE_SOCKS5_PAGE_REASON=PROFILE_CLEANUP_FAILED',out.getvalue())
        self.assertIn('NATIVE_HTTP_SITE_AUTH=NOT_RUN',out.getvalue())
        row['cases'][3].update(status='PASS',stage='OBSERVE',exit_code='00000000')
        row['cases'][3].pop('reason')
        with contextlib.redirect_stdout(io.StringIO()),self.assertRaises(ValueError):
            run.receipt_summary(json.dumps(row))

    def test_unconfirmed_stage_is_explicit_failure_not_invalid_schema(self):
        row=self.row()
        row['cases'][0].update(status='FAIL',reason='STAGE_UNCONFIRMED',stage='UNKNOWN')
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertFalse(run.receipt_summary(json.dumps(row)))
        self.assertIn('NATIVE_HTTP_PAGE_REASON=STAGE_UNCONFIRMED',out.getvalue())

    def test_startup_directory_failure_is_not_retried(self):
        row=self.row()
        row['startup']['direct'].update(status='FAIL',reason='STARTUP_DIRECTORY_FAILED',exit_code='UNAVAILABLE')
        row['startup']['selected']='NONE'
        for case in row['cases']:
            case.update(status='FAIL',reason='STARTUP_BLOCKED',stage='UNKNOWN',exit_code='UNAVAILABLE')
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(run.receipt_summary(json.dumps(row)))
        row['startup']['cargo'].update(status='PASS',reason='OK',exit_code='00000000')
        row['startup']['selected']='CARGO'
        with contextlib.redirect_stdout(io.StringIO()),self.assertRaises(ValueError):
            run.receipt_summary(json.dumps(row))

    def test_certificate_is_fixture_only(self):
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from datetime import datetime, timezone, timedelta
        with tempfile.TemporaryDirectory() as d:
            pem,key,der,thumb=run.make_cert(Path(d))
            cert=x509.load_pem_x509_certificate(pem.read_bytes())
            self.assertEqual(cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName),['service.example.test'])
            self.assertEqual(cert.subject,cert.issuer)
            self.assertEqual(cert.fingerprint(hashes.SHA1()).hex().upper(),thumb)
            self.assertEqual(cert.public_bytes(serialization.Encoding.DER),der.read_bytes())
            self.assertTrue(key.is_file() and der.is_file())
            self.assertNotIn(b'PRIVATE KEY',pem.read_bytes())
            self.assertLessEqual(cert.not_valid_before_utc,datetime.now(timezone.utc))
            self.assertGreater(cert.not_valid_after_utc,datetime.now(timezone.utc))
            self.assertLessEqual(cert.not_valid_after_utc-cert.not_valid_before_utc,timedelta(hours=4,minutes=5,seconds=1))

    def test_certificate_independent_per_invocation(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            first=run.make_cert(Path(a))
            second=run.make_cert(Path(b))
            self.assertNotEqual(first[3],second[3])
            self.assertNotEqual(first[2].read_bytes(),second[2].read_bytes())


class PythonGateTests(unittest.TestCase):
    def row(self):
        return {'groups':[{'count':n,'issues':[]} for n in run.EXPECTED_COUNTS]}

    def test_exact_count_and_redacted_error(self):
        row=self.row()
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertTrue(run.python_summary(json.dumps(row),0))
            row['groups'][6]['issues']=[[3,'RESET']]
            self.assertFalse(run.python_summary(json.dumps(row),1))
        self.assertIn('PYTHON_GROUP_07_CASE_003=RESET',out.getvalue())
        self.assertIn('PYTHON_TESTS=152',out.getvalue())

    def test_invalid_private_text_not_printed(self):
        row=self.row();row['groups'][0]['issues']=[[1,'secret']]
        out=io.StringIO()
        with contextlib.redirect_stdout(out),self.assertRaises(ValueError):
            run.python_summary(json.dumps(row),1)
        self.assertEqual(out.getvalue(),'')

    def test_count_redistribution_and_return_code_not_passed(self):
        row=self.row();row['groups'][0]['count']-=1;row['groups'][1]['count']+=1
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(run.python_summary(json.dumps(row),0))
            self.assertFalse(run.python_summary(json.dumps(self.row()),1))

    def test_runner_reports_test_ordinals_without_messages(self):
        import python_gate
        class Sample(unittest.TestCase):
            def test_a(self):
                self.fail('private text')
            def test_b(self):
                raise ConnectionResetError('private text')
            def test_c(self):
                self.skipTest('private text')
        suite=unittest.defaultTestLoader.loadTestsFromTestCase(Sample)
        with patch.object(unittest.TestLoader,'loadTestsFromName',return_value=suite):
            rows=python_gate.execute(('sample',))
        self.assertEqual(rows,[{'count':3,'issues':[[1,'ASSERTION'],[2,'RESET'],[3,'SKIP']]}])
        self.assertNotIn('private text',repr(rows))


class PreparationTests(unittest.TestCase):
    def test_timeout_stage_whitelist(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'stage.txt'
            self.assertEqual(run.last_stage(path),'UNKNOWN')
            for stage in run.PREP_FAILURES:
                path.write_text(stage,encoding='utf-8')
                self.assertEqual(run.last_stage(path),stage)
            for invalid in ('private path','CERTIFICATE_STORE_ADD\nsecret','x'*130):
                path.write_text(invalid,encoding='utf-8')
                self.assertEqual(run.last_stage(path),'UNKNOWN')

    def test_timeout_reports_no_cleanup_claim(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def timeout(argv, cwd, **kwargs):
                (root/'windows-stage.txt').write_text('CERTIFICATE_STORE_ADD',encoding='utf-8')
                raise subprocess.TimeoutExpired(argv,1,output=b'private output')
            out=io.StringIO()
            with patch.object(run,'command',side_effect=timeout),contextlib.redirect_stdout(out):
                with self.assertRaises(subprocess.TimeoutExpired):
                    run.isolate_command(root/'fixture.exe',root,(root/'a',root/'b',root/'c','A'*40),
                                        root/'receipt.json',root,{},timeout=1)
            self.assertEqual(out.getvalue(),'WINDOWS_PREP_TIMEOUT_STAGE=CERTIFICATE_STORE_ADD\nWINDOWS_PREP_CLEANUP=NOT_CONFIRMED\n')

    def test_public_preflight_rejects_nonhosted_runner(self):
        with patch.dict(os.environ,{'RUNNER_TEMP':'unused','RUNNER_ENVIRONMENT':'self-hosted'},clear=True), \
                patch.object(run.os,'name','nt'),patch.object(run.tempfile,'TemporaryDirectory') as temp, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(run.environment_preflight(),1)
            temp.assert_not_called()

    def test_ready_and_cleanup_required(self):
        for cleanup, expected in (('PASS', True), ('FAIL', False)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(run.preparation_summary(f'IWXA_PREP_RESULT=READY\nIWXA_PREP_CLEANUP={cleanup}\n'.encode()), expected)
            self.assertIn('WINDOWS_PREPARATION=PASS', out.getvalue())

    def test_all_fixed_failure_stages(self):
        for stage in run.PREP_FAILURES:
            out = io.StringIO()
            with self.subTest(stage=stage), contextlib.redirect_stdout(out):
                self.assertFalse(run.preparation_summary(f'IWXA_PREP_RESULT={stage}\nIWXA_PREP_CLEANUP=PASS\n'.encode()))
            self.assertIn(f'WINDOWS_PREP_{stage}=FAIL', out.getvalue())

    def test_unknown_or_duplicate_diagnostics_rejected(self):
        for raw in (b'', b'IWXA_PREP_RESULT=private-path\nIWXA_PREP_CLEANUP=PASS',
                    b'IWXA_PREP_RESULT=READY\nIWXA_PREP_RESULT=READY\nIWXA_PREP_CLEANUP=PASS',
                    b'IWXA_PREP_RESULT=READY\nIWXA_PREP_CLEANUP=unknown'):
            out = io.StringIO()
            with self.subTest(raw=raw), contextlib.redirect_stdout(out):
                self.assertFalse(run.preparation_summary(raw))
            self.assertEqual(out.getvalue(), 'WINDOWS_PREP_DIAGNOSTIC=FAIL\n')

    def test_unrelated_private_output_never_published(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertTrue(run.preparation_summary(b'private-text\nIWXA_PREP_RESULT=READY\nIWXA_PREP_CLEANUP=PASS\n'))
        self.assertNotIn('private-text', out.getvalue())


if __name__=='__main__':unittest.main()
