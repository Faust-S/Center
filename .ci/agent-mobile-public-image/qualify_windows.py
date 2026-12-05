"""Public Windows CPU experiment; no product source, credentials or user data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time

import psutil
from PIL import Image, ImageStat

# Source checkout and GGUF download are owned by the preceding public study.
# Import those helpers only at actual execution, so pure preparation tests
# require neither a checkout nor a model download.
def require(ok, reason):
    if not ok:
        raise ValueError(reason)

LCM_URL = ('https://huggingface.co/latent-consistency/lcm-lora-sdv1-5/resolve/'
           'a260c1aa72149ce7a22636e834f52f5e2701da7f/pytorch_lora_weights.safetensors')
LCM_SHA = '8f90d840e075ff588a58e22c6586e2ae9a6f7922996ee6649a7f01072333afe4'
LCM_BYTES = 134621556
LCM_NAME = 'lcm-lora-sdv1-5.safetensors'
PROMPT = 'A bright red apple on a plain white table, studio photograph'
SIZE = 512


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def build_windows(src, out):
    from qualify import ENGINE_REV, verify_source, run
    verify_source(src)
    flags = ['-DSD_BUILD_EXAMPLES=ON', '-DSD_SERVER_BUILD_FRONTEND=OFF',
             '-DSD_WEBP=OFF', '-DSD_WEBM=OFF', '-DSD_BUILD_SHARED_LIBS=OFF',
             '-DSD_BUILD_SHARED_GGML_LIB=OFF', '-DSD_USE_UPSTREAM_GGML=OFF',
             '-DSD_USE_SYSTEM_GGML=OFF', '-DSD_CUDA=OFF', '-DSD_VULKAN=OFF',
             '-DSD_HIPBLAS=OFF', '-DSD_OPENCL=OFF', '-DSD_SYCL=OFF',
             '-DGGML_NATIVE=OFF', '-DGGML_OPENMP=OFF', '-DGGML_RPC=OFF']
    # Exact host only, not a universal Windows distribution.
    run(['cmake', '-S', src, '-B', out, '-G', 'Visual Studio 17 2022', '-A', 'x64', *flags])
    run(['cmake', '--build', out, '--config', 'Release', '--target', 'sd-cli', '--parallel', '1'], timeout=3600)
    exe = out / 'bin' / 'Release' / 'sd-cli.exe'
    require(exe.is_file(), 'WINDOWS_CLI_MISSING')
    verify_source(src)
    version = run([exe, '--version'], capture=True)
    match = re.fullmatch(r'stable-diffusion\.cpp version [^\r\n]+, commit ([a-f0-9]{7,40})', version)
    require(match and ENGINE_REV.startswith(match[1]), 'WINDOWS_VERSION')
    devices = run([exe, '--list-devices'], capture=True)
    require(any(line.split('\t', 1)[0].casefold() == 'cpu' and '\t' in line for line in devices.splitlines()), 'CPU_DEVICE_MISSING')
    return exe, version, devices


def download_lcm(dest):
    # Original donor's download_model expects GGUF; this component is safetensors.
    import urllib.request
    part = dest.with_suffix('.part')
    count = 0
    digest = hashlib.sha256()
    require(not dest.exists() and not part.exists(), 'LCM_DEST_EXISTS')
    try:
        with urllib.request.urlopen(LCM_URL, timeout=120) as source, part.open('xb') as out:
            require(source.geturl().startswith('https://'), 'LCM_PROTOCOL')
            while chunk := source.read(1024 * 1024):
                count += len(chunk)
                require(count <= LCM_BYTES, 'LCM_SIZE')
                digest.update(chunk)
                out.write(chunk)
        require(count == LCM_BYTES and digest.hexdigest() == LCM_SHA, 'LCM_IDENTITY')
        part.rename(dest)
    finally:
        part.unlink(missing_ok=True)


def arguments(exe, model, lora, prompt_file, target, accelerated):
    args = [exe, '-m', model, '--backend', 'cpu', '--prompt-file', prompt_file,
            '--width', SIZE, '--height', SIZE, '--seed', 42, '--threads', 4,
            '--disable-image-metadata', '-o', target]
    if accelerated:
        args += ['--steps', 4, '--cfg-scale', 1, '--sampling-method', 'lcm',
                 '--scheduler', 'lcm', '--lora-model-dir', lora.parent,
                 '--lora-apply-mode', 'at_runtime', '-v']
    else:
        args += ['--steps', 12, '--cfg-scale', 7, '--sampling-method', 'euler_a', '--scheduler', 'discrete']
    return [str(x) for x in args]


def observed_lcm(log, lora):
    text = re.sub(r'\x1b\[[0-9;]*[mK]', '', log)
    if ('skip incompatible LoRA' in text or 'LoRA graph execution failed' in text
            or re.search(r'\([1-9]\d* / \d+\) incompatible LoRA tensors', text)):
        return False
    rows = re.findall(r'(?m)^\[I\] diffusion: \((\d+) / (\d+)\) LoRA tensors have been applied, lora_file_path = (.+?) --- lora\.hpp:\d+$', text)
    expected = os.path.normcase(os.path.normpath(str(lora.resolve())))
    return bool(rows) and all((a, b) == ('834', '834') and os.path.normcase(os.path.normpath(path)) == expected
                              for a, b, path in rows)


def inspect_image(path):
    require(path.is_file() and 0 < path.stat().st_size <= 8 * 1024 * 1024, 'PNG_SIZE')
    with Image.open(path) as image:
        require(image.format == 'PNG' and image.size == (SIZE, SIZE), 'PNG_FORMAT')
        image.verify()
    with Image.open(path) as image:
        rgb = image.convert('RGB')
        spread = max(ImageStat.Stat(rgb).stddev)
        require(spread >= 5, 'PNG_EMPTY')
        return {'sha256': sha(path), 'pixelSha256': hashlib.sha256(rgb.tobytes()).hexdigest(),
                'bytes': path.stat().st_size, 'size': [SIZE, SIZE], 'maxChannelStddev': round(spread, 3)}


def generate(exe, model, lora, result, temp, accelerated):
    name = 'lcm' if accelerated else 'standard'
    prompt_file = temp / (name + '.txt')
    prompt_file.write_text(PROMPT + ('<lora:lcm-lora-sdv1-5:1>' if accelerated else ''), encoding='utf-8')
    target, log = result / (name + '.png'), temp / (name + '.log')
    start = time.monotonic()
    peak = 0
    with log.open('wb') as stream, subprocess.Popen(arguments(exe, model, lora, prompt_file, target, accelerated),
            cwd=temp, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT) as child:
        try:
            process = psutil.Process(child.pid)
            while child.poll() is None:
                try:
                    memory = process.memory_info()
                    peak = max(peak, memory.rss, getattr(memory, 'peak_wset', 0))
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
                require(time.monotonic() - start < 1800, 'INFERENCE_TIMEOUT')
                time.sleep(.1)
            if child.returncode != 0:
                stream.flush()
                print(log.read_text(encoding='utf-8', errors='replace')[-8000:], flush=True)
                raise RuntimeError('INFERENCE_EXIT_' + str(child.returncode))
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    duration = round((time.monotonic() - start) * 1000)
    raw = log.read_text(encoding='utf-8', errors='replace')
    if accelerated and not observed_lcm(raw, lora):
        print(raw[-8000:], flush=True)
        raise ValueError('LCM_NOT_APPLIED')
    require(peak > 0, 'MEMORY_NOT_OBSERVED')
    row = inspect_image(target)
    row.update({'durationMs': duration, 'observedPeakWorkingSetBytes': peak,
                'memoryMeasurement': '100ms samples including Windows peak_wset when available',
                'backendRequested': 'cpu', 'seed': 42, 'threads': 4, 'steps': 4 if accelerated else 12,
                'lcmApplied': True if accelerated else None, 'image': target.name})
    return row


def qualify(result):
    from qualify import (ENGINE_REV, ENGINE_TREE, GGML_REV, MODEL_URL,
                         MODEL_BYTES, MODEL_SHA, checkout, download_model)
    require(sys.platform == 'win32' and platform.machine().lower() in ('amd64', 'x86_64'), 'WINDOWS_X64_REQUIRED')
    result.mkdir(parents=True, exist_ok=False)
    report = {'engineRevision': ENGINE_REV, 'engineTree': ENGINE_TREE, 'ggmlRevision': GGML_REV,
              'scope': 'public original Windows CPU only', 'windowsBuild': 'NOT_RUN',
              'actualInference': 'NOT_RUN', 'semanticQuality': 'NOT_RUN',
              'GPU': 'NOT_RUN', 'installedAgent': 'NOT_RUN', 'images': []}
    try:
        with tempfile.TemporaryDirectory(prefix='sd-qa-') as folder:
            root = Path(folder)
            source = root / 'source'
            checkout(source)
            exe, version, devices = build_windows(source, root / 'build')
            report.update({'windowsBuild': 'PASS', 'cliSha256': sha(exe), 'version': version,
                           'devices': devices, 'systemRamBytes': psutil.virtual_memory().total,
                           'platform': platform.platform(), 'logicalCPU': os.cpu_count()})
            model, lora = root / 'sd15.gguf', root / LCM_NAME
            download_model(model, MODEL_URL, MODEL_BYTES, MODEL_SHA)
            download_lcm(lora)
            report.update({'modelSha256': sha(model), 'lcmSha256': sha(lora)})
            for accelerated in (False, True):
                row = generate(exe, model, lora, result, root, accelerated)
                report['images'].append(row)
                print(json.dumps(row), flush=True)
            require(report['images'][0]['pixelSha256'] != report['images'][1]['pixelSha256'], 'IMAGES_IDENTICAL')
            report['actualInference'] = 'PASS'
            report['speedRatio'] = report['images'][0]['durationMs'] / report['images'][1]['durationMs']
    except Exception as exc:
        report['failure'] = type(exc).__name__ + ': ' + str(exc)
        raise
    finally:
        (result / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result', type=Path, required=True)
    qualify(parser.parse_args().result.resolve())
