import unittest,tempfile
from pathlib import Path
from gui_gate import verify_flow,isolation_result,diagnostic,observation

def sample(scheme='http'):
    return {'schema':'IWXA_INSTALLED_PROXY_GUI/2','scheme':scheme,'status':'PASS','stage':'CLEANUP','detail':'OK',
        'app_closed':True,'core_stopped':True,'phases':{k:{'connects':c,'a':a,'b':b,'credential_seen':False}
        for k,c,a,b in [('configure',0,0,0),('open',2,1,0),('tabs',5,2,1),('close',5,2,1),('reopen',7,3,1)]}}
class Gate(unittest.TestCase):
    def test_exact(self):
        self.assertTrue(verify_flow(sample(),'http'))
    def test_exact_protocol_and_schema(self):
        self.assertTrue(verify_flow(sample('socks5'),'socks5'))
        self.assertFalse(verify_flow(sample('socks5'),'http'))
        self.assertFalse(verify_flow(sample('http'),'socks5'))
        self.assertFalse(verify_flow(sample('direct'),'direct'))
        self.assertFalse(verify_flow(sample()|{'schema':'IWXA_INSTALLED_PROXY_GUI/1'},'http'))
    def test_no_false_pass(self):
        for key,val in [('status','FAIL'),('stage','OPEN'),('core_stopped',False),('app_closed',False)]:
            self.assertFalse(verify_flow(sample()|{key:val},'http'))
        for phase,key,val in [('open','a',0),('tabs','b',0),('tabs','a',1),('reopen','a',2),('close','a',3),('open','credential_seen',True),('open','connects',True)]:
            row=sample();row['phases'][phase][key]=val
            self.assertFalse(verify_flow(row,'http'))
    def test_fixed_isolation(self):
        with tempfile.TemporaryDirectory() as temp:
            file=Path(temp)/'status'
            file.write_text('IWXA_PREP_RESULT=READY\nIWXA_PREP_CLEANUP=PASS\n',encoding='utf-16')
            self.assertEqual(isolation_result(file),('READY','PASS'))
            file.write_text('IWXA_PREP_RESULT=private\nIWXA_PREP_CLEANUP=PASS\n',encoding='utf-8')
            self.assertEqual(isolation_result(file),('UNKNOWN','PASS'))
    def test_fixed_diagnostics(self):
        self.assertEqual(diagnostic({'stage':'OPEN','detail':'PROXY_ROUTE'}),('OPEN','PROXY_ROUTE'))
        for detail in ('OPEN_NATIVE_PROXY_PEER','OPEN_NATIVE_PROXY_ENDPOINT','OPEN_NATIVE_PROXY_BIND','OPEN_NATIVE_PROXY_CREATE','OPEN_NATIVE_PROXY_HIDE','OPEN_NATIVE_CREATE_UNCONFIRMED','OPEN_NATIVE_HIDE_UNCONFIRMED','OPEN_NATIVE_PROFILE'):
            self.assertEqual(diagnostic({'stage':'OPEN','detail':detail}),('OPEN',detail))
        self.assertEqual(diagnostic({'stage':'OPEN','detail':'OPEN_NATIVE_C:/private'}),('OPEN','UNKNOWN'))
        self.assertEqual(diagnostic({'stage':'ADMISSION','detail':'ADMISSION_SETUP_REGISTRATION'}),
                         ('ADMISSION','ADMISSION_SETUP_REGISTRATION'))
        self.assertEqual(diagnostic({'stage':'ADMISSION','detail':'C:/private'}),
                         ('ADMISSION','UNKNOWN'))
        self.assertEqual(diagnostic({'stage':'private','detail':'private'}),('UNKNOWN','UNKNOWN'))

    def test_observation_only_bounded_integers(self):
        row={'schema':'IWXA_WEBVIEW_OBSERVATION/1','expected_profile_chars':230,
             'before_processes':2,'after_processes':3,'guest_directories':1,'endpoint_files':0}
        self.assertEqual(observation(row),{k:v for k,v in row.items() if k!='schema'})
        for changed in ({'guest_directories':False},{'before_processes':'private'},
                        {'private_path':'C:/private'},{'endpoint_files':2},{'expected_profile_chars':32768}):
            self.assertEqual(observation(row|changed),{'observation':'NOT_CONFIRMED'})
