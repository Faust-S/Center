import hashlib
import os
from pathlib import Path
import sys
from delivery_crypto import encrypt_file, PIN, TREE

def main():
    app,test,output=map(Path,sys.argv[1:])
    assert app.is_file() and not app.is_symlink() and app.stat().st_size>0
    assert test.is_file() and not test.is_symlink() and test.stat().st_size>0
    if (PIN, TREE) != (os.environ.get('PIN'), os.environ.get('TREE')):
        raise ValueError('APK_ENVELOPE_SOURCE_ID_MISMATCH')
    assert not output.exists()
    output.mkdir(mode=0o700)
    pub=Path(__file__).with_name("owner.pub.pem").read_bytes()
    sealed=output/"IWXA-Mobile-Agent-0.5.6-dev.12-test.apk.iwxae"
    plain_sha,cipher_sha=encrypt_file(app,sealed,pub)
    with test.open("rb") as f:
        test_sha=hashlib.file_digest(f,"sha256").hexdigest()
    print("APK_CIPHER_SHA256="+cipher_sha)
    print("APK_BYTES="+str(app.stat().st_size))
    # Inputs for authenticity are authenticated by the envelope header. Do
    # not emit source output, test-app contents, plaintext hashes or file paths.
    assert len(plain_sha)==len(test_sha)==64 and len(PIN)==len(TREE)==40

if __name__=="__main__":
    main()
