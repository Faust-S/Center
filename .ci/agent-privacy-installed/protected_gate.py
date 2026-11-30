"""Strict evidence predicates for the existing activated One Dist."""
import re

ARTIFACT='iwxa-kernel-k036-protected-history-20261129-candidate.1'
RUNTIME_SHA='3753c891d7712f7c47dda79696dccb427b0ec8245b034bf77f0e62ebc58bbbaa'
ACTIVATION_PATH='t3-one-dist/_iwxa/protected-project-process-activation.json'
OWNER_PATH='t3-original-owner/access-control/original-personal-workspace-owner.mjs'
RUNTIME_PATH='t3-one-dist/_iwxa/runtime/0.3.6/runtime.js'
RECEIPT_PATH='t3-one-core/one-dist-receipt.json'

def sha(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}',value) is not None

def verify_assembly(row,receipt_sha,gate_sha):
    return (type(row) is dict and sha(receipt_sha) and sha(gate_sha)
            and row.get('original_qualified_artifact')==ARTIFACT
            and row.get('original_protected_history_read_registered') is True
            and row.get('original_protected_history_write_activated') is True
            and row.get('original_protected_activation_receipt_sha256')==receipt_sha
            and row.get('original_protected_activation_gate_sha256')==gate_sha
            and sha(row.get('original_protected_activation_file_sha256'))
            and row.get('original_runtime_sha256')==RUNTIME_SHA)

def verify_manifest(manifest,assembly):
    if (type(manifest) is not dict or type(assembly) is not dict
            or manifest.get('t3_original_one_dist_included') is not True
            or manifest.get('t3_original_signer_included') is not True
            or type(manifest.get('files')) is not list):return False
    rows=manifest['files']
    expected={ACTIVATION_PATH:assembly.get('original_protected_activation_file_sha256'),
              RUNTIME_PATH:RUNTIME_SHA,OWNER_PATH:None,RECEIPT_PATH:None}
    for path,digest in expected.items():
        entries=[r for r in rows if type(r) is dict and r.get('path')==path]
        if len(entries)!=1 or not sha(entries[0].get('sha256')):return False
        if path==ACTIVATION_PATH and not sha(digest):return False
        if digest is not None and entries[0]['sha256']!=digest:return False
    return True
