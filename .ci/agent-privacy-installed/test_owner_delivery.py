import sys,unittest
from pathlib import Path
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from owner_delivery import personal_pass,personal_diagnostics,PERSONAL_FIELDS,MODELING_FIELDS

class DeliveryGateTests(unittest.TestCase):
    def proof(self):
        return dict.fromkeys(PERSONAL_FIELDS+MODELING_FIELDS,True)|{
            'status':'PASS','qualification_scope':'PERSONAL_RELEASE',
            'extended_k03_qualification_executed':False,
            'installed_k03_real_source_task_result_restart_verified':False,
            'installed_original_personal_read_only_method_preview_verified':False}
    def data(self):
        return 'IWXA_SETUP_LOCAL_RUNTIME_WITNESS_PASS\nIWXA_SETUP_LOCAL_REPAIR_AND_CONFIRM_PASS\nIWXA_SETUP_LOCAL_NATIVE_INSTALL_AND_PRESERVE_PASS'
    def test_complete_personal_pass(self):
        self.assertTrue(personal_pass(self.proof(),self.data(),0,True,True))
    def test_false_or_truthy_proof_rejected(self):
        for key in PERSONAL_FIELDS+MODELING_FIELDS:
            for value in (False,1,'PASS',None):
                self.assertFalse(personal_pass(self.proof()|{key:value},self.data(),0,True,True))
    def test_incomplete_owner_receipts_rejected(self):
        self.assertFalse(personal_pass(self.proof(),'PASS',0,True,True))
        self.assertFalse(personal_pass(self.proof(),self.data(),1,True,True))
        self.assertFalse(personal_pass(self.proof(),self.data(),0,False,True))
        self.assertFalse(personal_pass(self.proof(),self.data(),0,True,False))
    def test_personal_failure_phase_visible_without_private_data(self):
        data=personal_diagnostics({'status':'FAIL','phase':'PERSONAL_COLD_GUI',
            'personal_stage':'METHOD_HISTORY_COLD','personal_reason':'AGENT_NATIVE_PERSONAL_METHOD_HISTORY_STALE',
            'personal_input_phase':'READBACK','private':'SECRET'},'SETUP_LOCAL_WITNESS_EXIT_FAILED SECRET',1)
        self.assertEqual(data['PERSONAL_WITNESS_PHASE'],'PERSONAL_COLD_GUI')
        self.assertEqual(data['PERSONAL_WITNESS_STAGE'],'METHOD_HISTORY_COLD')
        self.assertEqual(data['PERSONAL_WITNESS_REASON'],'AGENT_NATIVE_PERSONAL_METHOD_HISTORY_STALE')
        self.assertNotIn('SECRET',str(data))
    def test_unknown_fields_and_strings_not_emitted(self):
        data=personal_diagnostics({'phase':'SECRET','personal_reason':'SECRET','personal_stage':'SECRET'},'SECRET',1)
        self.assertNotIn('SECRET',str(data))
    def test_absent_receipt_distinguished(self):
        self.assertEqual(personal_diagnostics({},'SETUP_LOCAL_WITNESS_EXIT_FAILED',1)['PERSONAL_PROOF_PRESENT'],'NO')

if __name__=='__main__':unittest.main()
