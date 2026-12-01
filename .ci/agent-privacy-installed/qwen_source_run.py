"""Source-only diagnostics of the exact private Agent. Never uploads artifacts."""
import os,re,sys,tempfile
from pathlib import Path
from admit import admit,PIN,TREE
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status
from qwen_source_probe import STAGES

def run(q,token):
    if not token or not q.checkout(token,PIN,TREE):return False
    token=''
    python=q.venv('qwenqa',['requirements-ci.txt'])
    if python is None:return False
    tests=['tests/test_agent04_real_qwen_answer_quality.py','tests/test_agent05_basic_runtime_error_clarity.py',
           'tests/test_iwxa_basic_model_binding.py','tests/test_iwxa_basic_model_download.py',
           'tests/test_iwxa_basic_runtime_addon.py','tests/test_iwxa_basic_runtime_versions.py',
           'tests/test_privacy_proxy_transport.py']
    code,data=q.run('QWEN_SOURCE_REGRESSION',[python,'-m','pytest','-q',*tests],cwd=q.src,timeout=600,report=False)
    status('QWEN_SOURCE_REGRESSION','PASS' if code==0 else 'FAIL')
    counts=re.findall(r'(?m)^.*?(\d+) passed(?:,| in )',data)
    if len(counts)==1:status('QWEN_SOURCE_TESTS_PASSED',int(counts[0]))
    if code:q.diagnostics('QWEN_SOURCE_REGRESSION',data)
    root=q.root/'qwen';root.mkdir()
    child=Path(__file__).with_name('qwen_source_probe.py').resolve()
    exit_code,result=q.run('QWEN_ACTUAL_PINNED_RUNTIME',[python,'-B',child,q.src,root],cwd=q.src,timeout=1800,report=False)
    observed={}
    allowed_reasons={'addon_download_failed','addon_archive_invalid','addon_install_readback_failed',
          'addon_archive_digest_mismatch','addon_archive_size_mismatch','addon_target_not_empty','addon_windows_x64_only',
          'basic_model_download_failed','basic_model_download_digest_mismatch','basic_model_download_size_mismatch',
          'basic_model_download_redirect_forbidden','basic_model_download_disk_space_insufficient',
          'basic_model_digest_mismatch','basic_runtime_component_missing','basic_runtime_component_changed',
          'basic_runtime_model_not_active','basic_runtime_timeout','basic_runtime_start_failed',
          'basic_runtime_output_invalid','basic_runtime_output_frame_invalid','basic_runtime_output_empty',
          'basic_runtime_native_memory_unavailable','basic_runtime_native_dependency_unavailable',
          'basic_runtime_native_instruction_unsupported','basic_runtime_native_crash',
          'basic_runtime_generation_failed','basic_runtime_model_digest_changed','probe_readback_failed',
          'BasicGGUFError','OSError','ValueError','TimeoutError','HTTPError','URLError','KeyError','TypeError','ImportError','ModuleNotFoundError','OTHER'}
    for line in result.splitlines():
        key,sep,value=line.partition('=')
        if sep and ((key in STAGES and value in ('PASS','FAIL')) or
           (key=='QWEN_STAGE' and value in STAGES) or (key=='QWEN_REASON' and value in allowed_reasons)):
            if key in observed:raise ValueError('duplicate_probe_status')
            observed[key]=value;status('REAL_QWEN_'+key,value)
    good=exit_code==0 and all(observed.get(k)=='PASS' for k in STAGES)
    status('QWEN_ACTUAL_PINNED_RUNTIME','PASS' if good else 'FAIL')
    return good and code==0

def main():
    root=None;good=False
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-qwen-source-',dir=os.environ['RUNNER_TEMP']))
        good=run(Qualification(root),token)
    except Exception:status('QWEN_SOURCE_INTERNAL','FAIL')
    finally:
        token=''
        if root is not None:
            clean=cleanup_private(root);status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL');good=good and clean
    status('NATIVE_INSTALLER_BUILD','NOT_RUN')
    status('INSTALLED_PRODUCT_ACCEPTANCE','NOT_RUN')
    status('QWEN_SOURCE_DIAGNOSTICS','PASS' if good else 'FAIL')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
