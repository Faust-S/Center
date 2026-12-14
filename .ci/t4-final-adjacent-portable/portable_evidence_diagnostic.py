"""Structured synthetic-test diagnostics, no arbitrary exception text or paths."""
import sys,unittest,tempfile
from pathlib import Path
folder=Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0,str(folder))
import test_native_engineering_evidence as tests
import native_engineering_evidence as checker

NAMES=["test_exact_receipts_read_only","test_wrong_fields_and_exact_types","test_absent_input","test_invalid_json","test_hash_and_expected_identity","test_marker_must_be_complete_line","test_rollback_identity_and_scope","test_package_identity_and_owner_flags","test_manifest_inventory","test_marker_order_and_uniqueness","test_bounds","test_symlink_refused","test_changed_earlier_file_at_final_recheck","test_path_ctime_is_not_used_as_handle_identity","test_reopened_handle_checks_each_identity_field","test_same_handle_checks_each_identity_field","test_replacement_with_same_bytes_and_mtime_rejected"]
SAFE_TYPES={"AssertionError","FileNotFoundError","PermissionError","OSError","ValueError","TypeError","UnicodeError","Rejected"}
SAFE_CODES={"path_not_canonical","reparse_path","input_changed","lifecycle_markers_invalid","file_invalid","wrong_file_type","path_outside_output"}
CHECKER=Path(checker.__file__).resolve()
TEST=Path(tests.__file__).resolve()
class Result(unittest.TestResult):
    def __init__(self,name):
        super().__init__()
        self.name=name
        self.details=set()
    def report(self,err):
        typ,value,tb=err
        kind=typ.__name__ if typ.__name__ in SAFE_TYPES else "OTHER"
        code=str(value) if type(value) is checker.Rejected and str(value) in SAFE_CODES else "OTHER"
        errno=getattr(value,"errno",None)
        winerror=getattr(value,"winerror",None)
        errno=errno if type(errno) is int and abs(errno)<100000 else -1
        winerror=winerror if type(winerror) is int and abs(winerror)<100000 else -1
        coords={}
        while tb:
            path=Path(tb.tb_frame.f_code.co_filename).resolve()
            if path==CHECKER:coords["CHECKER"]=tb.tb_lineno
            if path==TEST:coords["TEST"]=tb.tb_lineno
            tb=tb.tb_next
        if not coords:coords={"NONE":0}
        for label,line in coords.items():
            self.details.add((kind,label,line,code,errno,winerror))
    def addError(self,test,err):
        self.report(err);super().addError(test,err)
    def addFailure(self,test,err):
        self.report(err);super().addFailure(test,err)
    def addSubTest(self,test,subtest,err):
        if err:self.report(err)
        super().addSubTest(test,subtest,err)
    def addSkip(self,test,reason):
        self.details.add(("SKIP_SYMLINK" if reason=="symlink creation unavailable" else "SKIP_OTHER","NONE",0,"OTHER",-1,-1))
        super().addSkip(test,reason)

def main():
    if set(unittest.defaultTestLoader.getTestCaseNames(tests.EvidenceTests))!=set(NAMES):return 2
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)/"output"
        tests.fixture(root)
        raw=checker.text((root/tests.LOG).read_bytes())
        print("FIXTURE_CRCRLF="+str(raw.count(chr(13)+chr(13)+chr(10))),flush=True)
        print("FIXTURE_CRLF="+str(raw.count(chr(13)+chr(10))),flush=True)
    good=True
    for name in NAMES:
        result=Result(name)
        unittest.TestSuite([tests.EvidenceTests(name)]).run(result)
        state="ERROR" if result.errors else "FAIL" if result.failures else "SKIP" if result.skipped else "UNEXPECTED" if result.expectedFailures or result.unexpectedSuccesses or result.testsRun!=1 else "PASS"
        print("METHOD",name,state,flush=True)
        for detail in sorted(result.details):
            print("DETAIL",name,*detail,flush=True)
        good=good and state=="PASS"
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
