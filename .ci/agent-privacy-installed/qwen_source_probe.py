"""Execute original, unmodified model download/binding/provider on Windows.
No Agent installer, T3 rebuild, external user data or product acceptance."""
import os,sys,tempfile
from pathlib import Path

STAGES=('RUNTIME_PLAN','RUNTIME_INSTALL','MODEL_PLAN','MODEL_DOWNLOAD','MODEL_SELECT','MODEL_ACTIVATE','INFERENCE','COLD_READBACK')
def emit(key,value):
    print(key+'='+str(value),flush=True)
def require(ok):
    if not ok:raise ValueError('probe_readback_failed')

def probe(src,root):
    sys.path.insert(0,str(src))
    from runtime.iwxa_basic_gguf import BasicGGUFError
    from runtime.iwxa_basic_runtime_addon import addon_plan,addon_install,addon_status
    from runtime.iwxa_basic_model_download import model_download_plan,download_official_model
    from runtime.iwxa_basic_model_binding import BasicRuntimeModelBinding
    from adapters.iwxa_basic_model_provider import BasicGGUFProvider
    settings=root/'settings';settings.mkdir()
    binding=BasicRuntimeModelBinding(settings)
    step='RUNTIME_PLAN'
    try:
        plan=addon_plan(binding.component_root)
        require(plan['version']=='b11827' and plan['archive_sha256']=='2740eeac6ed9b727a3a1002f5a42e74defa3c4cbb9a8b42b11356a07f969cb13')
        emit(step,'PASS')
        step='RUNTIME_INSTALL'
        row=addon_install(binding.component_root,plan_sha256=plan['plan_sha256'],confirmed=True,accept_license=True)
        require(row['verified'] is True and row['installed'] is True)
        emit(step,'PASS')
        step='MODEL_PLAN'
        offer='QWEN3_0_6B_Q8_0'
        plan=model_download_plan(settings,offer)
        require(plan['model_id']==offer and plan['sha256']=='9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031' and plan['size_bytes']==639446688)
        emit(step,'PASS')
        step='MODEL_DOWNLOAD'
        row=download_official_model(settings,offer,plan['plan_sha256'],confirmed=True,accept_license=True)
        require(row['download_performed'] is True and row['sha256']==plan['sha256'])
        emit(step,'PASS')
        step='MODEL_SELECT'
        pin=binding.select(row['file_path'],plan['sha256'],license_id=plan['license'],source=plan['source'],confirmed=True,license_acknowledged=True)
        require(pin['active'] is False and pin['pin']['digest']==plan['sha256'])
        emit(step,'PASS')
        step='MODEL_ACTIVATE'
        active=binding.set_active(True,confirmed=True)
        require(active['ready'] is True and active['active'] is True)
        emit(step,'PASS')
        step='INFERENCE'
        provider=BasicGGUFProvider({'settings':{'settings_root':str(settings),'reasoning_effort_level':-1}})
        result=provider.generate(system='Answer briefly and directly.',prompt='What is two plus two? Answer in one short sentence.',max_output_tokens=128,timeout_seconds=180)
        require(isinstance(result.get('text'),str) and bool(result['text'].strip()) and result.get('remote_fallback_performed') is False and result.get('model')==active['pin']['name'])
        emit(step,'PASS')
        step='COLD_READBACK'
        fresh=BasicRuntimeModelBinding(settings)
        require(fresh.status()['ready'] is True and fresh.require_for_inference()['digest']==plan['sha256'])
        emit(step,'PASS')
        return True
    except Exception as error:
        emit('QWEN_STAGE',step)
        emit(step,'FAIL')
        # Only class and fixed code from original source. Never raw exception text.
        code=str(error)
        allowed=('addon_download_failed','addon_archive_invalid','addon_install_readback_failed',
          'addon_archive_digest_mismatch','addon_archive_size_mismatch','addon_target_not_empty','addon_windows_x64_only',
          'basic_model_download_failed','basic_model_download_digest_mismatch','basic_model_download_size_mismatch',
          'basic_model_download_redirect_forbidden','basic_model_download_disk_space_insufficient',
          'basic_model_digest_mismatch','basic_runtime_component_missing','basic_runtime_component_changed',
          'basic_runtime_model_not_active','basic_runtime_timeout','basic_runtime_start_failed',
          'basic_runtime_output_invalid','basic_runtime_output_frame_invalid','basic_runtime_output_empty',
          'basic_runtime_native_memory_unavailable','basic_runtime_native_dependency_unavailable',
          'basic_runtime_native_instruction_unsupported','basic_runtime_native_crash',
          'basic_runtime_generation_failed','basic_runtime_model_digest_changed','probe_readback_failed')
        emit('QWEN_REASON',code if code in allowed else type(error).__name__ if type(error).__name__ in ('BasicGGUFError','OSError','ValueError','TimeoutError','HTTPError','URLError','KeyError','TypeError','ImportError','ModuleNotFoundError') else 'OTHER')
        return False

if __name__=='__main__':
    raise SystemExit(0 if probe(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()) else 1)
