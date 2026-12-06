"""Original public packages; qualify optional Flint supply using one existing Node."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

import qualify_flint as flint

LOCK_SHA = 'bed6470bb030b7a6267d89ab33a06ce07ca4c6e8d3b1fcc17dc05771c71f46fa'
NODE_VERSION = '22.23.5'
NODE_ARCHIVE_SHA = '4a191082e9706866830379d577d2cc8a50c776fcd9436a8d061b063ed0d9a0e3'
NODE_SHA = '247e9693d316da9857e44990e5e11709f596f18112251b8026ec6eed80bdf38a'
NPM_VERSION = '10.9.2'
NPM_URL = 'https://registry.npmjs.org/npm/-/npm-10.9.2.tgz'

def sha(path, algorithm='sha256'):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()

def acquire(url, path):
    with urllib.request.urlopen(url, timeout=120) as response, path.open('xb') as target:
        shutil.copyfileobj(response, target)

def main():
    root, source, output = map(lambda x: Path(x).resolve(), sys.argv[1:4])
    root.mkdir()
    output.mkdir()
    work = root / 'temporary-supply'
    work.mkdir()
    lock = source / 'package-lock.json'
    flint.require(sha(lock)==LOCK_SHA, 'ORIGINAL_LOCK')
    lock_bytes=lock.read_bytes()
    shutil.copyfile(lock, root/'package-lock.json')
    (root/'package.json').write_text(json.dumps({'name':'flint-public-qualification','version':'1.0.0','private':True,'dependencies':{'flint-chart-mcp':'1.1.1'}}),encoding='utf-8')
    # Reuse immutable public lock bytes for subsequent product source work.
    encoded=base64.b64encode(lock_bytes).decode('ascii')
    for i, pos in enumerate(range(0,len(encoded),4000)):
        print(f'PUBLIC_FLINT_LOCK_{i:03d}={encoded[pos:pos+4000]}',flush=True)
    archive = work/'node.zip'
    acquire('https://nodejs.org/dist/v'+NODE_VERSION+'/node-v'+NODE_VERSION+'-win-x64.zip', archive)
    flint.require(sha(archive)==NODE_ARCHIVE_SHA,'NODE_ARCHIVE')
    shared=root/'shared-node'
    shared.mkdir()
    node=shared/'node.exe'
    with zipfile.ZipFile(archive) as z, z.open('node-v'+NODE_VERSION+'-win-x64/node.exe') as source_stream, node.open('xb') as target:
        shutil.copyfileobj(source_stream,target)
    flint.require(sha(node)==NODE_SHA,'NODE_EXACT')
    flint.require(subprocess.check_output([str(node),'--version'],text=True).strip()=='v'+NODE_VERSION,'NODE_VERSION')
    npm_archive=work/'npm.tgz'
    with urllib.request.urlopen('https://registry.npmjs.org/npm/'+NPM_VERSION,timeout=60) as response:
        meta=json.load(response)
    integrity=meta['dist']['integrity']
    flint.require(meta['dist']['tarball']==NPM_URL and integrity.startswith('sha512-'),'NPM_ORIGIN')
    acquire(NPM_URL,npm_archive)
    actual='sha512-'+base64.b64encode(bytes.fromhex(sha(npm_archive,'sha512'))).decode('ascii')
    flint.require(actual==integrity,'NPM_ARCHIVE')
    npm_size=npm_archive.stat().st_size
    npm_sha=sha(npm_archive)
    with tarfile.open(npm_archive,'r:gz') as t:
        t.extractall(work/'npm',filter='data')
    npm=work/'npm/package/bin/npm-cli.js'
    flint.require(subprocess.check_output([str(node),str(npm),'--version'],text=True).strip()==NPM_VERSION,'NPM_VERSION')
    for config in ('user.npmrc','global.npmrc'):
        (work/config).write_text('',encoding='ascii')
    env={k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA','SYSTEMDRIVE','HOMEDRIVE','HOMEPATH','COMSPEC','PATH'}}
    args=[str(node),str(npm),'ci','--ignore-scripts','--no-audit','--no-fund','--registry=https://registry.npmjs.org/','--cache='+str(work/'cache'),'--userconfig='+str(work/'user.npmrc'),'--globalconfig='+str(work/'global.npmrc')]
    subprocess.run(args,cwd=root,env=env,check=True,timeout=240)
    flint.require(sha(root/'package-lock.json')==LOCK_SHA,'LOCK_CHANGED')
    package_files=[p for p in (root/'node_modules').rglob('*') if p.is_file()]
    flint.require(not any(p.name.casefold()=='node.exe' for p in package_files),'DUPLICATE_NODE')
    installed_bytes=sum(p.stat().st_size for p in package_files)
    cache_bytes=sum(p.stat().st_size for p in (work/'cache').rglob('*') if p.is_file())
    receipt={'node_version':NODE_VERSION,'node_sha256':NODE_SHA,'npm_version':NPM_VERSION,
             'npm_url':NPM_URL,'npm_integrity':integrity,'npm_sha256':npm_sha,'npm_bytes':npm_size,
             'lock_sha256':LOCK_SHA,'installed_bytes':installed_bytes,'installed_files':len(package_files),
             'cache_bytes':cache_bytes,'extra_node_exe':0}
    # Remove temporary npm executable, archive and cache before original MCP starts.
    shutil.rmtree(work)
    flint.require(not work.exists(),'TEMPORARY_SUPPLY_REMAINS')
    os.environ['PATH']=str(shared)+os.pathsep+os.environ['PATH']
    flint.require(Path(shutil.which('node')).resolve()==node,'SHARED_NODE_NOT_SELECTED')
    sys.argv=[sys.argv[0],str(root),str(output)]
    flint.main()
    receipt['qualification']=json.loads((output/'receipt.json').read_text(encoding='utf-8'))['status']
    (output/'shared-node-supply.json').write_bytes(flint.canonical(receipt))
    print('SHARED_NODE_SUPPLY='+json.dumps(receipt),flush=True)

if __name__=='__main__':
    main()
