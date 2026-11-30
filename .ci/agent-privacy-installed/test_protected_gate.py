import unittest
from protected_gate import *

R='a'*64
G='b'*64
F='c'*64

def assembly():
    return {'original_qualified_artifact':ARTIFACT,'original_protected_history_read_registered':True,
            'original_protected_history_write_activated':True,
            'original_protected_activation_receipt_sha256':R,
            'original_protected_activation_gate_sha256':G,
            'original_protected_activation_file_sha256':F,'original_runtime_sha256':RUNTIME_SHA}

def manifest():
    return {'t3_original_one_dist_included':True,'t3_original_signer_included':True,'files':[
        {'path':ACTIVATION_PATH,'sha256':F},{'path':RUNTIME_PATH,'sha256':RUNTIME_SHA},
        {'path':OWNER_PATH,'sha256':'d'*64},{'path':RECEIPT_PATH,'sha256':'e'*64}]}

class ProtectedGate(unittest.TestCase):
    def test_exact(self):
        self.assertTrue(verify_assembly(assembly(),R,G))
        self.assertTrue(verify_manifest(manifest(),assembly()))
    def test_no_old_kernel_or_missing_activation(self):
        for key,value in [('original_qualified_artifact','old'),('original_protected_history_write_activated',False),
                          ('original_protected_history_read_registered',1),
                          ('original_runtime_sha256','0'*64),('original_protected_activation_receipt_sha256',G),
                          ('original_protected_activation_gate_sha256',R),('original_protected_activation_file_sha256','private')]:
            self.assertFalse(verify_assembly(assembly()|{key:value},R,G))
        self.assertFalse(verify_assembly(assembly(),'private',G))
    def test_no_missing_or_duplicate_file(self):
        for row in manifest()['files']:
            m=manifest();m['files']=[r for r in m['files'] if r!=row]
            self.assertFalse(verify_manifest(m,assembly()))
            m=manifest();m['files'].append(row)
            self.assertFalse(verify_manifest(m,assembly()))
    def test_no_hash_or_owner_substitution(self):
        for index in (0,1):
            m=manifest();m['files'][index]['sha256']='0'*64
            self.assertFalse(verify_manifest(m,assembly()))
        self.assertFalse(verify_manifest(manifest()|{'t3_original_signer_included':False},assembly()))
        self.assertFalse(verify_manifest(manifest()|{'t3_original_one_dist_included':1},assembly()))
        self.assertFalse(verify_manifest(manifest(),{}))
