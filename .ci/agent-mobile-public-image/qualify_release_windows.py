"""Qualify the pinned ORIGINAL public Windows CPU distribution, not Agent."""
import argparse
import json
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

from qualify_windows import require, sha, generate, download_lcm, LCM_NAME, LCM_SHA

ENGINE_REV = 'e637c7bccd35aa8841d67fb942ba72918176826c'
ARCHIVE_NAME = 'sd-master-e637c7b-bin-win-cpu-x64.zip'
ARCHIVE_URL = ('https://github.com/leejet/stable-diffusion.cpp/releases/download/'
               'master-1141-e637c7b/' + ARCHIVE_NAME)
ARCHIVE_BYTES = 19123577
ARCHIVE_SHA = 'dae8a190227736d987486ab7d7697616ad1dea872f758e5ca550ad7e6692311c'


def download_release(path):
    count = 0
    with urllib.request.urlopen(ARCHIVE_URL, timeout=120) as source, path.open('xb') as out:
        require(source.geturl().startswith('https://'), 'ARCHIVE_PROTOCOL')
        while chunk := source.read(1024 * 1024):
            count += len(chunk)
            require(count <= ARCHIVE_BYTES, 'ARCHIVE_SIZE')
            out.write(chunk)
    require(count == ARCHIVE_BYTES and sha(path) == ARCHIVE_SHA, 'ARCHIVE_IDENTITY')


def extract_release(archive, root):
    # The ZIP identity is verified by the caller. Also use explicit bounded
    # extraction so the exact installed tree can become the supply manifest.
    root.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(archive) as zf:
        rows = zf.infolist()
        require(1 <= len(rows) <= 256, 'ARCHIVE_ENTRIES')
        require(sum(row.file_size for row in rows) <= 256 * 1024 * 1024, 'ARCHIVE_EXPANDED_SIZE')
        seen = set()
        for row in rows:
            name = row.filename.rstrip('/')
            relative = PurePosixPath(name)
            require(bool(name) and not relative.is_absolute() and '\\' not in name
                    and all(re.fullmatch(r'[A-Za-z0-9_.+ -]+', part) and part not in ('.', '..')
                            and not part.endswith(('.', ' ')) for part in name.split('/')),
                    'ARCHIVE_PATH')
            key = str(relative).casefold()
            require(key not in seen and not stat.S_ISLNK(row.external_attr >> 16), 'ARCHIVE_DUPLICATE_OR_LINK')
            seen.add(key)
            destination = root.joinpath(*relative.parts)
            if row.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(row) as source, destination.open('xb') as out:
                    shutil.copyfileobj(source, out)
                require(destination.stat().st_size == row.file_size, 'ARCHIVE_FILE_SIZE')
    files = [{'path': p.relative_to(root).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p)}
             for p in sorted(root.rglob('*')) if p.is_file()]
    candidates = [root / row['path'] for row in files if Path(row['path']).name.lower() == 'sd-cli.exe']
    require(len(candidates) == 1, 'ARCHIVE_CLI_AMBIGUOUS')
    return candidates[0], files


def observe(exe):
    def query(flag):
        return subprocess.run([str(exe), flag], cwd=exe.parent, check=True, timeout=30,
                              capture_output=True, text=True, encoding='utf-8', errors='replace').stdout.strip()
    version = query('--version')
    match = re.fullmatch(r'stable-diffusion\.cpp version [^\r\n]+, commit ([a-f0-9]{7,40})', version)
    require(match and ENGINE_REV.startswith(match[1]), 'RELEASE_VERSION')
    devices = query('--list-devices')
    require(any(line.split('\t', 1)[0].casefold() == 'cpu' and '\t' in line for line in devices.splitlines()),
            'RELEASE_CPU_DEVICE')
    return version, devices


def qualify(result):
    from qualify import MODEL_URL, MODEL_BYTES, MODEL_SHA, download_model
    require(sys.platform == 'win32' and platform.machine().lower() in ('amd64', 'x86_64'), 'WINDOWS_X64_REQUIRED')
    result.mkdir(parents=True, exist_ok=False)
    receipt = {'scope': 'original public release, Windows x64 CPU LCM only',
               'engineRevision': ENGINE_REV, 'archiveSha256': ARCHIVE_SHA,
               'archiveBytes': ARCHIVE_BYTES, 'archive': 'NOT_RUN', 'nativeProbe': 'NOT_RUN',
               'actualInference': 'NOT_RUN', 'standardReleaseInference': 'NOT_RUN',
               'installedAgent': 'NOT_RUN', 'GPU': 'NOT_RUN', 'semanticQuality': 'NOT_RUN'}
    try:
        with tempfile.TemporaryDirectory(prefix='sd-release-') as folder:
            root = Path(folder)
            archive = root / ARCHIVE_NAME
            download_release(archive)
            exe, files = extract_release(archive, root / 'release')
            receipt.update({'archive': 'PASS', 'files': files,
                            'executableRelativePath': exe.relative_to(root / 'release').as_posix(),
                            'cliSha256': sha(exe)})
            version, devices = observe(exe)
            receipt.update({'nativeProbe': 'PASS', 'version': version, 'devices': devices})
            print(json.dumps({'release': receipt}), flush=True)
            model, lora = root / 'sd15.gguf', root / LCM_NAME
            download_model(model, MODEL_URL, MODEL_BYTES, MODEL_SHA)
            download_lcm(lora)
            require(sha(model) == MODEL_SHA and sha(lora) == LCM_SHA, 'WEIGHT_IDENTITY')
            row = generate(exe, model, lora, result, root, True)
            receipt.update({'actualInference': 'PASS', 'image': row})
            print(json.dumps({'image': row}), flush=True)
    except Exception as exc:
        receipt['failure'] = type(exc).__name__ + ': ' + str(exc)
        raise
    finally:
        (result / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result', required=True, type=Path)
    qualify(parser.parse_args().result.resolve())
