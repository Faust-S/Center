"""Actual upstream Real-ESRGAN x4plus on a native larger public photo, Windows CPU.

No Agent files, private models, user images, or GPU qualification.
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

MODEL_URL = 'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth'
MODEL_BYTES = 67040989
MODEL_SHA = '4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1'
SOURCE_REV = 'a4abfb2979a7bbff3f69f58f58ae324608821e27'
SOURCES = {
    '00003': ('inputs/00003.png', 164429, '00cad23adf5d658caf03a0a2874f0c89d96c5ddc'),
    'OST_009': ('inputs/OST_009.png', 718095, '10bbc831acb7065827a14eb7e0538312a8d6f3e2'),
    '00017_gray': ('inputs/00017_gray.png', 69970, '79af68e8aa0f036211734b7271633d88b2fc8f0d'),
}
CLI_SHA = '7559fe35b74b00478c4a9098ec91c06fb3f9f1d6718e12209dc3d5802b2ef661'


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


def qualify(result):
    require(sys.platform=='win32' and platform.machine().lower() in ('amd64','x86_64'),'WINDOWS_X64')
    result.mkdir(parents=True,exist_ok=False)
    receipt={'scope':'PUBLIC_ORIGINAL_REALESRGAN_NATIVE_LARGE_CPU','engineRevision':ENGINE_REV,
             'archiveSha256':ARCHIVE_SHA,'archiveBytes':ARCHIVE_BYTES,'modelSha256':MODEL_SHA,
             'modelBytes':MODEL_BYTES,'sourceRevision':SOURCE_REV,'archive':'NOT_RUN',
             'weights':'NOT_RUN','actualUpscale':'NOT_RUN','semanticQuality':'NOT_RUN',
             'installedAgent':'NOT_RUN','GPU':'NOT_RUN','cases':[]}
    try:
        with tempfile.TemporaryDirectory(prefix='public-realesrgan-') as folder:
            root=Path(folder)
            archive=root/ARCHIVE_NAME
            download_release(archive)
            exe,_=extract_release(archive,root/'release')
            require(sha(exe)==CLI_SHA,'CLI_IDENTITY')
            version,devices=observe(exe)
            receipt.update(archive='PASS',cliSha256=CLI_SHA,version=version,devices=devices)
            model=root/'RealESRGAN_x4plus.pth'
            download(MODEL_URL,model,MODEL_BYTES,digest=MODEL_SHA)
            receipt['weights']='PASS'
            candidates = []
            for name,(path,size,blob) in SOURCES.items():
                source=root/(name+'.png')
                source_sha=download('https://raw.githubusercontent.com/xinntao/Real-ESRGAN/'+SOURCE_REV+'/'+path,
                                    source,size,blob=blob)
                prepared=result/(name+'-source.png')
                with Image.open(source) as im:
                    image=ImageOps.exif_transpose(im).convert('RGB')
                print(json.dumps({'candidate':name,'nativeSize':list(image.size),'sourceSha256':source_sha}),flush=True)
                if (16<=min(image.size) and max(image.size)<=1024
                        and (image.width*image.height>65536 or max(image.size)>512)):
                    candidates.append((image.width*image.height,name,blob,source,source_sha,image))
            require(bool(candidates),'NO_PUBLIC_LARGE_SOURCE')
            # Prefer a rectangular original, then the smallest candidate.
            _,name,blob,source,source_sha,image=min(candidates,key=lambda row:(row[5].width==row[5].height,row[0],row[1]))
            if True:
                prepared=result/(name+'-source.png')
                image.save(prepared,format='PNG')
                prepared_sha=sha(prepared)
                out=result/(name+'-realesrgan.png')
                elapsed,peak=execute(exe,model,prepared,out,root,root/(name+'.log'))
                expected=(image.width*4,image.height*4)
                baseline=result/(name+'-bicubic.png')
                reference=image.resize(expected,Image.Resampling.BICUBIC)
                reference.save(baseline,format='PNG')
                with Image.open(out,formats=['PNG']) as generated:
                    generated.load()
                    require(generated.size==expected,'NOT_X4')
                    rgb=generated.convert('RGB')
                    d=ImageChops.difference(reference,rgb)
                    channels=d.split()
                    changed=ImageChops.lighter(ImageChops.lighter(channels[0],channels[1]),channels[2])
                    count=expected[0]*expected[1]-changed.histogram()[0]
                    require(count>0 and max(ImageStat.Stat(rgb).stddev)>0,'NO_NEURAL_DIFFERENCE')
                    mse=sum(x*x for x in ImageStat.Stat(d).rms)/3
                require(sha(source)==source_sha and sha(prepared)==prepared_sha and sha(model)==MODEL_SHA,'INPUT_CHANGED')
                row={'case':name,'sourceGitBlob':blob,'sourceSha256':source_sha,
                     'preparedSha256':prepared_sha,'inputSize':list(image.size),'outputSize':list(expected),
                     'scale':4,'durationMs':elapsed,'observedPeakWorkingSetBytes':peak,'outputSha256':sha(out),
                     'outputBytes':out.stat().st_size,'bicubicSha256':sha(baseline),
                     'pixelsDifferentFromBicubic':count,'totalPixels':expected[0]*expected[1],
                     'rgbMseVsBicubic':round(mse,4),'backendRequested':'cpu','threads':4}
                receipt['cases'].append(row)
                print(json.dumps({'case':row}),flush=True)
            require(len(receipt['cases'])==1,'CASES')
            receipt['actualUpscale']='PASS'
            print(json.dumps(receipt),flush=True)
    except Exception as exc:
        receipt['failure']=type(exc).__name__+': '+str(exc)
        raise
    finally:
        (result/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result',required=True,type=Path)
    qualify(parser.parse_args().result.resolve())
