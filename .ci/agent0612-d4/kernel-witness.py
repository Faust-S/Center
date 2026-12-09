import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

def serialize(root, files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_STORED) as out:
        for name, digest in sorted(files.items()):
            path = root/name
            assert path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root.resolve())
            data = path.read_bytes()
            assert hashlib.sha256(data).hexdigest() == digest
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            out.writestr(entry, data)
    return buffer.getvalue()

if __name__ == '__main__':
    first, second, record, stage, output = map(Path, sys.argv[1:])
    row = json.loads(record.read_text())
    subject = json.loads(stage.read_text())
    files = {r['path']: r['sha256'] for r in row['files']}
    assert len(files) == len(row['files']) == 4 and first.resolve() != second.resolve()
    a, b = serialize(first, files), serialize(second, files)
    assert a == b
    assert hashlib.sha256(a).hexdigest() == row['archiveSha256'] == subject['expectedArtifacts']['kernelArchiveSha256']
    with output.open('xb') as f:
        f.write(a)
