"""Public-only pinned upstream Vulkan distribution preflight; not GPU inference."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import platform
import stat
import subprocess
import tempfile
import urllib.request
from urllib.parse import urlsplit
import zipfile

ENGINE = 'e637c7bccd35aa8841d67fb942ba72918176826c'
ARCHIVE = 'sd-master-e637c7b-bin-win-vulkan-x64.zip'
BYTES = 31077171
DIGEST = '85759479401535711cf8c43e60de9e64ff67a30fbbb76828eb20dcca432155fa'
URL = 'https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1141-e637c7b/' + ARCHIVE
HOSTS = {'github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def allowed(url):
    p = urlsplit(url)
    return (p.scheme == 'https' and p.hostname in HOSTS and p.username is None
            and p.password is None and p.port in (None,443))


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require(allowed(newurl), 'ORIGIN')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(path):
    digest, count = hashlib.sha256(), 0
    opener = urllib.request.build_opener(Redirect())
    req = urllib.request.Request(URL, headers={'User-Agent':'IWXA-public-qualification','Accept-Encoding':'identity'})
    with opener.open(req, timeout=60) as response, path.open('xb') as output:
        require(allowed(response.geturl()),'FINAL_ORIGIN')
        while chunk := response.read(1024*1024):
            count += len(chunk)
            require(count <= BYTES,'ARCHIVE_SIZE')
            digest.update(chunk)
            output.write(chunk)
    require(count == BYTES and digest.hexdigest() == DIGEST,'ARCHIVE_IDENTITY')


def extract(path, root):
    root.mkdir()
    files, seen, total = {}, set(), 0
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        require(1 <= len(entries) <= 200,'ARCHIVE_COUNT')
        for entry in entries:
            name = entry.filename
            rel = PurePosixPath(name)
            windows = PureWindowsPath(name)
            key = name.casefold()
            require(name and not rel.is_absolute() and not windows.drive
                    and not windows.is_absolute() and '\\' not in name
                    and all(x not in ('','.','..') and ':' not in x for x in name.rstrip('/').split('/'))
                    and key not in seen and not entry.flag_bits & 1,'ARCHIVE_PATH')
            seen.add(key)
            if entry.is_dir():
                continue
            require(stat.S_IFMT(entry.external_attr >> 16) in (0,stat.S_IFREG),'ARCHIVE_FILE_TYPE')
            total += entry.file_size
            require(0 <= entry.file_size <= 300_000_000 and total <= 500_000_000,'ARCHIVE_UNPACKED_LIMIT')
            target = root.joinpath(*rel.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            digest, count = hashlib.sha256(), 0
            with archive.open(entry) as source, target.open('xb') as output:
                while chunk := source.read(1024*1024):
                    count += len(chunk)
                    require(count <= entry.file_size,'ARCHIVE_ENTRY_SIZE')
                    digest.update(chunk)
                    output.write(chunk)
            require(count == entry.file_size,'ARCHIVE_ENTRY_SIZE')
            files[name] = {'bytes':count,'sha256':digest.hexdigest()}
    cli = [root.joinpath(*PurePosixPath(name).parts) for name in files if PurePosixPath(name).name == 'sd-cli.exe']
    require(len(cli)==1,'CLI_NOT_UNIQUE')
    return cli[0],files,total


def probe(exe, arg):
    try:
        result = subprocess.run([str(exe),arg],cwd=exe.parent,stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=40,check=False)
        return {'returncode':result.returncode,'output':result.stdout.decode('utf-8',errors='replace')[-16000:]}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {'error':type(exc).__name__+': '+str(exc)}


def qualify(result):
    require(os.name=='nt' and platform.machine().lower() in ('amd64','x86_64'),'WINDOWS_X64')
    result.mkdir(parents=True,exist_ok=False)
    receipt = {'scope':'PUBLIC_ORIGINAL_WINDOWS_VULKAN_DISTRIBUTION','engineRevision':ENGINE,
               'archiveSha256':DIGEST,'archiveBytes':BYTES,'archive':'NOT_RUN','manifest':'NOT_RUN',
               'nativeProbe':'NOT_RUN','gpuInference':'NOT_RUN','installedAgent':'NOT_RUN'}
    try:
        with tempfile.TemporaryDirectory(prefix='iwxa-vulkan-public-') as temp:
            root = Path(temp)
            path = root/ARCHIVE
            download(path)
            receipt['archive']='PASS'
            exe,files,total = extract(path,root/'release')
            receipt.update(manifest='PASS',files=files,unpackedBytes=total,
                           cli=str(exe.relative_to(root/'release')).replace('\\','/'),
                           cliSha256=hashlib.sha256(exe.read_bytes()).hexdigest())
            try:
                ctypes.WinDLL('vulkan-1.dll',winmode=0x800)
                receipt['systemVulkanLoader']='PRESENT'
            except OSError as exc:
                receipt['systemVulkanLoader']='UNAVAILABLE'
                receipt['loaderError']=str(exc)
            # Enumerating an advertised device is not evidence of inference or a
            # physical GPU. A virtual/software implementation may be exposed.
            receipt['version']=probe(exe,'--version')
            receipt['devices']=probe(exe,'--list-devices')
            version,devices=receipt['version'],receipt['devices']
            if (version.get('returncode')==0 and ENGINE[:7] in version.get('output','')
                    and devices.get('returncode')==0):
                receipt['nativeProbe']='PASS'
                receipt['advertisedDevices']=[line.split('\t',1) for line in devices['output'].splitlines()
                                                if '\t' in line]
                receipt['nonCpuDeviceAdvertised']=any(row[0].strip().casefold()!='cpu' for row in receipt['advertisedDevices'])
            else:
                receipt['nativeProbe']='FAIL'
                raise ValueError('NATIVE_VULKAN_PROBE_FAILED')
    except Exception as exc:
        receipt['failure']=type(exc).__name__+': '+str(exc)
        raise
    finally:
        (result/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(receipt),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result',required=True,type=Path)
    qualify(parser.parse_args().result.resolve())
