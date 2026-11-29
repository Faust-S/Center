import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import admit
import run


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
        return {'qualification':'FIXTURE_ONLY_NOT_FULL_NETWORK_COVERAGE','cases':[{'scheme':scheme,'mode':mode,'status':'PASS','private':'never_print'} for scheme,mode in run.CASES]}
    def test_only_fixed_labels(self):
        out=io.StringIO()
        with contextlib.redirect_stdout(out):self.assertTrue(run.receipt_summary(json.dumps(self.row())))
        self.assertNotIn('never_print',out.getvalue())
        self.assertEqual(out.getvalue().count('=PASS'),4)
    def test_incomplete_or_wrong_result_rejected(self):
        for rows in ([], self.row()['cases'][::-1], self.row()['cases']+[{}]):
            with self.subTest(rows=rows),self.assertRaises(ValueError):run.receipt_summary(json.dumps(self.row()|{'cases':rows}))
    def test_failure_not_promoted(self):
        row=self.row();row['cases'][2]['status']='FAIL'
        with contextlib.redirect_stdout(io.StringIO()):self.assertFalse(run.receipt_summary(json.dumps(row)))
    def test_certificate_is_fixture_only(self):
        from cryptography import x509
        with tempfile.TemporaryDirectory() as d:
            pem,key,der,thumb=run.make_cert(Path(d))
            cert=x509.load_pem_x509_certificate(pem.read_bytes())
            self.assertEqual(cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName),['service.example.test'])
            self.assertEqual(len(thumb),40)
            self.assertTrue(key.is_file() and der.is_file())


if __name__=='__main__':unittest.main()
