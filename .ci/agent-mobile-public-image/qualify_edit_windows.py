"""Original public Windows CPU image editing, without Agent or user data."""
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
import urllib.request
from io import BytesIO

import psutil
from PIL import Image, ImageChops, ImageOps
from qualify import MODEL_URL, MODEL_BYTES, MODEL_SHA, download_model, require
from qualify_windows import sha, inspect_image
from qualify_release_windows import (download_release, extract_release, observe,
                                     ARCHIVE_NAME, ARCHIVE_BYTES, ARCHIVE_SHA, ENGINE_REV)

CLI_SHA = '7559fe35b74b00478c4a9098ec91c06fb3f9f1d6718e12209dc3d5802b2ef661'
SOURCE_URL = ('https://raw.githubusercontent.com/leejet/stable-diffusion.cpp/'
              + ENGINE_REV + '/assets/img2img_output.png')
SOURCE_BLOB = '80579a184f1597d8eea1df05e5b8e94c67f2a907'
FLUX = (
    ('diffusion', 'flux-2-klein-4b-Q4_0.gguf',
     'leejet/FLUX.2-klein-4B-GGUF/resolve/4a253eddf43d4a449233a1cbd5fe8e8232110964/flux-2-klein-4b-Q4_0.gguf',
     2460378560, 'd1023499ef3f2f82ff7c50e6778495195c1b6cc34835741778868428111f9ff4'),
    ('encoder', 'Qwen3-4B-Q4_K_M.gguf',
     'unsloth/Qwen3-4B-GGUF/resolve/22c9fc8a8c7700b76a1789366280a6a5a1ad1120/Qwen3-4B-Q4_K_M.gguf',
     2497281312, 'f6f851777709861056efcdad3af01da38b31223a3ba26e61a4f8bf3a2195813a'),
    ('vae', 'full_encoder_small_decoder.safetensors',
     'black-forest-labs/FLUX.2-small-decoder/resolve/100d6aaf572fcc949b93b6dc9b1452f58e4dcd94/full_encoder_small_decoder.safetensors',
     249519092, 'ea4273f02d1fafbf8e1d1c2cf6018ed8748652eb0bf34f2dd91171f16f15ab62'),
)


def source_image(destination):
    with urllib.request.urlopen(SOURCE_URL, timeout=60) as response:
        require(response.geturl().startswith('https://'), 'SOURCE_PROTOCOL')
        raw = response.read(2 * 1024 * 1024 + 1)
    require(0 < len(raw) <= 2 * 1024 * 1024, 'SOURCE_SIZE')
    blob = hashlib.sha1(('blob %d\0' % len(raw)).encode('ascii') + raw).hexdigest()
    require(blob == SOURCE_BLOB, 'SOURCE_IDENTITY')
    with Image.open(BytesIO(raw), formats=['PNG']) as image:
        require(image.width * image.height <= 4_000_000, 'SOURCE_PIXELS')
        image.verify()
    with Image.open(BytesIO(raw), formats=['PNG']) as image:
        rgb = ImageOps.exif_transpose(image).convert('RGB')
        rgb.thumbnail((512,512), Image.Resampling.LANCZOS)
        canvas = Image.new('RGB',(512,512),'white')
        canvas.paste(rgb,((512-rgb.width)//2,(512-rgb.height)//2))
        canvas.save(destination,format='PNG')
    return {'url': SOURCE_URL, 'gitBlob': blob, 'originalSha256': hashlib.sha256(raw).hexdigest(),
            'preparedSha256':sha(destination), 'size':[512,512]}


def download_weights(path, relative, size, digest):
    url = 'https://huggingface.co/' + relative
    if path.suffix == '.gguf':
        return download_model(path, url, size, digest)
    part = path.with_suffix('.part')
    count = 0
    h = hashlib.sha256()
    try:
        with urllib.request.urlopen(url, timeout=120) as response, part.open('xb') as out:
            require(response.geturl().startswith('https://'), 'WEIGHT_PROTOCOL')
            while chunk := response.read(1024*1024):
                count += len(chunk)
                require(count <= size, 'WEIGHT_SIZE')
                h.update(chunk)
                out.write(chunk)
        require(count == size and h.hexdigest() == digest, 'WEIGHT_IDENTITY')
        part.rename(path)
    finally:
        part.unlink(missing_ok=True)


def edit_args(exe, paths, profile, source, prompt, output):
    args = [exe,'--backend','cpu','--prompt-file',prompt,'--width',512,'--height',512,
            '--seed',42,'--threads',4,'--disable-image-metadata','-o',output]
    if profile == 'SD15':
        require(set(paths)=={'model'}, 'MODEL_SLOTS')
        args += ['-m',paths['model'],'-i',source,'--strength','0.5','--steps',12,
                 '--cfg-scale',7,'--sampling-method','euler_a','--scheduler','discrete']
    elif profile == 'FLUX2_KLEIN_4B':
        require(set(paths)=={'diffusion','encoder','vae'}, 'MODEL_SLOTS')
        args += ['--diffusion-model',paths['diffusion'],'--llm',paths['encoder'],'--vae',paths['vae'],
                 '-r',source,'--steps',4,'--cfg-scale',1,'--sampling-method','euler','--scheduler','flux2']
    else:
        raise ValueError('PROFILE')
    return [str(x) for x in args]


def sampling(log, profile):
    text = re.sub(r'\x1b\[[0-9;]*[mK]', '', log)
    starts = re.findall(r'(?m)^\[I\] sampling started: method=([a-z_]+), steps=(\d+) --- sampling\.cpp:\d+\s*$',text)
    require(len(starts)==1,'SAMPLING_START')
    method,steps=starts[0];steps=int(steps)
    require(method==('euler_a' if profile=='SD15' else 'euler'),'SAMPLING_METHOD')
    require(0<steps<=12 if profile=='SD15' else steps==4,'SAMPLING_STEPS')
    require('[I] sampling completed,' in text,'SAMPLING_COMPLETED')
    return {'method':method,'observedSteps':steps}


def compare(source, output):
    with Image.open(source) as a, Image.open(output) as b:
        before,after=a.convert('RGB'),b.convert('RGB')
        r,g,bl=ImageChops.difference(before,after).split()
        mask=ImageChops.lighter(ImageChops.lighter(r,g),bl).point([0]+[255]*255)
        count=mask.histogram()[255]
        require(count>0,'IDENTICAL_OUTPUT')
        return {'changedPixels':count,'totalPixels':512*512,'changedBounds':list(mask.getbbox())}


def qualify(result, profile):
    require(sys.platform=='win32' and platform.machine().lower() in ('amd64','x86_64'),'WINDOWS_X64')
    result.mkdir(parents=True,exist_ok=False)
    receipt={'profile':profile,'engineRevision':ENGINE_REV,'archiveSha256':ARCHIVE_SHA,
             'archiveBytes':ARCHIVE_BYTES,'systemRamBytes':psutil.virtual_memory().total,
             'logicalCPU':os.cpu_count(),'archive':'NOT_RUN','weights':'NOT_RUN',
             'actualEdit':'NOT_RUN','semanticQuality':'NOT_RUN','installedAgent':'NOT_RUN','GPU':'NOT_RUN'}
    try:
        with tempfile.TemporaryDirectory(prefix='public-edit-') as folder:
            root=Path(folder)
            archive=root/ARCHIVE_NAME
            download_release(archive)
            exe,files=extract_release(archive,root/'release')
            require(sha(exe)==CLI_SHA,'CLI_IDENTITY')
            version,devices=observe(exe)
            receipt.update(archive='PASS',cliSha256=sha(exe),version=version,devices=devices)
            source=result/'source.png'
            receipt['source']=source_image(source)
            print(json.dumps({'preflight':receipt}),flush=True)
            if profile=='SD15':
                model=root/'sd15.gguf';download_model(model,MODEL_URL,MODEL_BYTES,MODEL_SHA)
                paths={'model':model};pins={'model':MODEL_SHA}
            else:
                paths={};pins={}
                for role,name,relative,size,digest in FLUX:
                    path=root/name
                    download_weights(path,relative,size,digest)
                    paths[role]=path;pins[role]=digest
                    print(json.dumps({'weight':role,'bytes':size,'sha256':digest}),flush=True)
            require(all(sha(path)==pins[role] for role,path in paths.items()),'WEIGHTS_CHANGED')
            receipt.update(weights='PASS',weightSha256=pins)
            prompt=root/'prompt.txt'
            prompt.write_text('A detailed photograph of a cat with amber eyes' if profile=='SD15' else
                              'Change the eye color of the cat to amber. Preserve its pose and background.',encoding='utf-8')
            target=result/'edited.png';log=root/'edit.log'
            started=time.monotonic();peak=0
            with log.open('wb') as stream,subprocess.Popen(edit_args(exe,paths,profile,source,prompt,target),
                    cwd=root,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT) as child:
                try:
                    process=psutil.Process(child.pid)
                    while child.poll() is None:
                        try:
                            memory=process.memory_info()
                            peak=max(peak,memory.rss,getattr(memory,'peak_wset',0))
                        except (psutil.NoSuchProcess,psutil.AccessDenied):
                            pass
                        require(time.monotonic()-started<(1800 if profile=='SD15' else 3600),'EDIT_TIMEOUT')
                        time.sleep(.1)
                    if child.returncode!=0:
                        stream.flush()
                        print(log.read_text(encoding='utf-8',errors='replace')[-12000:],flush=True)
                        raise RuntimeError('EDIT_EXIT_'+str(child.returncode))
                finally:
                    if child.poll() is None:
                        child.kill();child.wait()
            duration=round((time.monotonic()-started)*1000)
            raw=log.read_text(encoding='utf-8',errors='replace')
            print(raw[-8000:],flush=True)
            observed=sampling(raw,profile)
            require(peak>0,'MEMORY_NOT_OBSERVED')
            require(sha(source)==receipt['source']['preparedSha256'],'SOURCE_CHANGED')
            require(all(sha(path)==pins[role] for role,path in paths.items()),'WEIGHTS_CHANGED_AFTER')
            row=inspect_image(target)
            row.update(observed,**compare(source,target),durationMs=duration,observedPeakWorkingSetBytes=peak,
                       configuredSteps=12 if profile=='SD15' else 4,seed=42,threads=4,
                       strength=.5 if profile=='SD15' else None,backendRequested='cpu')
            receipt.update(actualEdit='PASS',image=row)
            print(json.dumps({'edit':row}),flush=True)
    except Exception as exc:
        receipt['failure']=type(exc).__name__+': '+str(exc)
        raise
    finally:
        (result/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result',required=True,type=Path)
    parser.add_argument('--profile',required=True,choices=('SD15','FLUX2_KLEIN_4B'))
    args=parser.parse_args()
    qualify(args.result.resolve(),args.profile)
