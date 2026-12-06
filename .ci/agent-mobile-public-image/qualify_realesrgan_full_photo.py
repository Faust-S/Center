"""Original model, two native public photographs on Windows x64.
Vulkan build uses explicit CPU for fallback qualification, not GPU inference.
No private source or user data.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
import urllib.request
from urllib.parse import urlsplit

import psutil
from PIL import Image, ImageChops, ImageOps, ImageStat
from qualify_release_windows import ARCHIVE_NAME, ARCHIVE_BYTES, ARCHIVE_SHA, ENGINE_REV, download_release, extract_release, observe
from qualify_windows import require, sha
import qualify_vulkan_windows as vk

MODEL_URL = 'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth'
MODEL_BYTES = 67040989
MODEL_SHA = '4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1'
CPU_CLI = '7559fe35b74b00478c4a9098ec91c06fb3f9f1d6718e12209dc3d5802b2ef661'
VULKAN_CLI = '474357274f7ec1d6ee089cf51e2b42bfffde3e8fe7d1163145eff0ec3f4db372'
CASES = {
 'hubble-vulkan': ('scikit-image/scikit-image','e8a42ba85aaf5fd9322ef9ca51bc21063b22fcae',
    'skimage/data/hubble_deep_field.jpg',527940,'50c1b81aea1d565d78741387b5279bbed0ba4ce8','vulkan'),
 'aloe-cpu': ('opencv/opencv','49486f61fb25722cbcf586b7f4320921d46fb38e',
    'samples/data/aloeL.jpg',315069,'4c192768e4ddd2ada20f91a5e0bd3648fbc78818','cpu'),
}

def allowed(url):
    p = urlsplit(url)
    return p.scheme == 'https' and p.hostname in (
        'github.com', 'raw.githubusercontent.com', 'release-assets.githubusercontent.com',
        'objects.githubusercontent.com') and p.username is None and p.password is None and p.port in (None, 443)


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require(allowed(newurl), 'SOURCE_ORIGIN')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url, target, size, *, digest=None, blob=None):
    require(allowed(url), 'SOURCE_ORIGIN')
    opener = urllib.request.build_opener(Redirect())
    count, h = 0, hashlib.sha256()
    with opener.open(urllib.request.Request(url, headers={'User-Agent':'IWXA-public-qualification',
                     'Accept-Encoding':'identity'}), timeout=120) as stream, target.open('xb') as out:
        require(allowed(stream.geturl()), 'FINAL_SOURCE_ORIGIN')
        while chunk := stream.read(1024*1024):
            count += len(chunk)
            require(count <= size, 'FILE_SIZE')
            h.update(chunk)
            out.write(chunk)
    require(count == size and (digest is None or h.hexdigest() == digest), 'FILE_IDENTITY')
    if blob:
        raw = target.read_bytes()
        require(hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==blob,'SOURCE_BLOB')
    return h.hexdigest()


def execute(exe, model, source, output, cwd, log):
    args = [str(exe), '-M','upscale','--upscale-model',str(model),'-i',str(source),
            '--upscale-repeats','1','--upscale-tile-size','128','--threads','4',
            '--backend','cpu','--disable-image-metadata','-o',str(output)]
    start, peak = time.monotonic(), 0
    with log.open('wb') as stream, subprocess.Popen(args,cwd=cwd,stdin=subprocess.DEVNULL,
            stdout=stream,stderr=subprocess.STDOUT) as child:
        try:
            proc = psutil.Process(child.pid)
            while child.poll() is None:
                try:
                    m = proc.memory_info()
                    peak = max(peak,m.rss,getattr(m,'peak_wset',0))
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
                require(time.monotonic()-start<3600,'UPSCALE_TIMEOUT')
                time.sleep(.1)
            require(child.returncode==0,'UPSCALE_EXIT_'+str(child.returncode))
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
            stream.flush()
            print(log.read_text(encoding='utf-8',errors='replace')[-10000:],flush=True)
    require(peak>0,'MEMORY_NOT_OBSERVED')
    return round((time.monotonic()-start)*1000),peak



def qualify(result, case):
    require(sys.platform=='win32' and platform.machine().lower() in ('amd64','x86_64'),'WINDOWS_X64')
    repository, revision, source_path, source_bytes, blob, variant = CASES[case]
    result.mkdir(parents=True,exist_ok=False)
    receipt={'scope':'PUBLIC_ORIGINAL_REALESRGAN_NATIVE_FULL_PHOTO','case':case,
             'engineRevision':ENGINE_REV,'engineDistribution':variant,'backendRequested':'cpu',
             'archiveSha256':vk.DIGEST if variant=='vulkan' else ARCHIVE_SHA,
             'archiveBytes':vk.BYTES if variant=='vulkan' else ARCHIVE_BYTES,
             'modelSha256':MODEL_SHA,'sourceRepository':repository,'sourceRevision':revision,
             'sourceGitBlob':blob,'archive':'NOT_RUN','weights':'NOT_RUN','actualUpscale':'NOT_RUN',
             'GPU':'NOT_RUN','semanticQuality':'NOT_RUN','installedAgent':'NOT_RUN'}
    try:
        with tempfile.TemporaryDirectory(prefix='public-photo-') as folder:
            root=Path(folder)
            if variant=='vulkan':
                archive=root/vk.ARCHIVE
                vk.download(archive)
                exe,files,_=vk.extract(archive,root/'release')
                require(len(files)==26 and sha(exe)==VULKAN_CLI,'VULKAN_DISTRIBUTION')
                version=vk.probe(exe,'--version')
                devices=vk.probe(exe,'--list-devices')
                require(version.get('returncode')==0 and ENGINE_REV[:7] in version.get('output','')
                        and devices.get('returncode')==0,'VULKAN_PROBE')
                require(any(line.split('\t',1)[0].strip().casefold()=='cpu' for line in devices['output'].splitlines() if '\t' in line),'VULKAN_CPU_DEVICE')
            else:
                archive=root/ARCHIVE_NAME
                download_release(archive)
                exe,_=extract_release(archive,root/'release')
                require(sha(exe)==CPU_CLI,'CPU_CLI')
                version,devices=observe(exe)
            receipt.update(archive='PASS',version=version,devices=devices,cliSha256=sha(exe))
            model=root/'RealESRGAN_x4plus.pth'
            download(MODEL_URL,model,MODEL_BYTES,digest=MODEL_SHA)
            receipt['weights']='PASS'
            src=root/'original.jpg'
            source_sha=download('https://raw.githubusercontent.com/'+repository+'/'+revision+'/'+source_path,src,source_bytes,blob=blob)
            with Image.open(src) as im:
                image=ImageOps.exif_transpose(im).convert('RGB')
            w,h=image.size
            require(min(w,h)>=800 and max(w,h)<=2048 and w*h<=2_500_000,'NATIVE_SOURCE_DIMENSIONS')
            # Exact source identity is pinned by the Git blob; do not assume a decoded dimension.
            require(case!='aloe-cpu' or max(w,h)>1024,'NATIVE_CASE_SCOPE')
            receipt.update(inputSize=[w,h],outputSize=[4*w,4*h],sourceSha256=source_sha)
            print(json.dumps({'nativeSource':receipt}),flush=True)
            prepared=result/'source.png'
            image.save(prepared,format='PNG')
            prepared_sha=sha(prepared)
            out=result/'realesrgan.png'
            elapsed,peak=execute(exe,model,prepared,out,exe.parent,root/'inference.log')
            expected=(4*w,4*h)
            require(out.stat().st_size<=180_000_000,'OUTPUT_BYTE_LIMIT')
            with Image.open(out,formats=['PNG']) as generated:
                generated.load()
                require(generated.size==expected and generated.mode=='RGB','NOT_NATIVE_X4_RGB')
                # Only preview-size comparisons; no claim about visual quality.
                size=(max(1,round(512*w/max(w,h))),max(1,round(512*h/max(w,h))))
                actual_preview=generated.resize(size,Image.Resampling.LANCZOS)
                reference=image.resize(expected,Image.Resampling.BICUBIC).resize(size,Image.Resampling.LANCZOS)
                actual_preview.save(result/'result-preview.png')
                reference.save(result/'bicubic-preview.png')
                d=ImageChops.difference(actual_preview,reference)
                require(max(ImageStat.Stat(d).extrema[i][1] for i in range(3))>0,'NO_DIFFERENCE_FROM_BICUBIC')
                mse=sum(n*n for n in ImageStat.Stat(d).rms)/3
            require(sha(src)==source_sha and sha(prepared)==prepared_sha and sha(model)==MODEL_SHA,'INPUT_CHANGED')
            receipt.update(actualUpscale='PASS',durationMs=elapsed,observedPeakWorkingSetBytes=peak,
                outputBytes=out.stat().st_size,outputSha256=sha(out),previewMseVsBicubic=round(mse,4),
                preparedSha256=prepared_sha,scale=4,threads=4,tile=128)
            # Persist complete original output, not just previews.
            print(json.dumps(receipt),flush=True)
    except Exception as exc:
        receipt['failure']=type(exc).__name__+': '+str(exc)
        raise
    finally:
        (result/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result',required=True,type=Path)
    parser.add_argument('--case',required=True,choices=CASES)
    args=parser.parse_args()
    qualify(args.result.resolve(),args.case)
