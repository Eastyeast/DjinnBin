#!/usr/bin/env python3
"""Enhanced Djinn v1 container. Integrity, not authenticity."""
import argparse
import hashlib
import hmac
import struct
import zipfile
from pathlib import Path
import tempfile

MAGIC = b'DJINN\r\n\x1a'
VERSION = 1
HEADER = struct.Struct('>8sHQ32s')  # magic, version, ZIP length, SHA-256

def pack(source, target):
    source, target = Path(source), Path(target)
    if target.exists():
        raise FileExistsError(target)
    if source.is_dir():
        if target.resolve().is_relative_to(source.resolve()):
            raise ValueError("Output must be outside source directory")
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / 'payload.zip'
            with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
                for f in sorted(source.rglob('*')):
                    if f.is_symlink():
                        raise ValueError('Symlinks are not allowed')
                    if f.is_file() and "__pycache__" not in f.relative_to(source).parts and f.suffix != ".pyc":
                        if f.resolve() == target.resolve():
                            raise ValueError('Output must be outside source directory')
                        z.write(f, f.relative_to(source).as_posix())
            return pack(archive, target)
    with zipfile.ZipFile(source) as z:
        if not {'info.json', 'app.py', 'LICENSE'} <= set(z.namelist()):
            raise ValueError('Missing required Djinn files')
        if z.testzip() is not None:
            raise ValueError('Corrupt ZIP')
    payload = source.read_bytes()
    with target.open('xb') as f:
        f.write(HEADER.pack(MAGIC, VERSION, len(payload), hashlib.sha256(payload).digest()))
        f.write(payload)

def verify(path):
    """Verify the exact open stream when supplied; leave it positioned at zero."""
    if hasattr(path, 'read'):
        return _verify_stream(path)
    with Path(path).open('rb') as f:
        return _verify_stream(f)

def _verify_stream(f):
    f.seek(0)
    try:
        raw = f.read(HEADER.size)
        if len(raw) != HEADER.size:
            raise ValueError('Truncated header')
        magic, version, size, expected = HEADER.unpack(raw)
        if magic != MAGIC or version != VERSION:
            raise ValueError('Unknown Djinn signature or version')
        if size > 210 * 1024 * 1024:
            raise ValueError("Enhanced Djinn payload is too large")
        digest = hashlib.sha256()
        actual = 0
        while chunk := f.read(1024 * 1024):
            actual += len(chunk)
            if actual > size:
                raise ValueError("Unexpected trailing data")
            digest.update(chunk)
        if actual != size or not hmac.compare_digest(digest.digest(), expected):
            raise ValueError('Integrity check failed: payload changed or truncated')
        with zipfile.ZipFile(f) as z:
            if not {'info.json', 'app.py', 'LICENSE'} <= set(z.namelist()):
                raise ValueError('Missing required Djinn files')
        return version, size, expected.hex()
    finally:
        f.seek(0)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    a = sub.add_parser('pack'); a.add_argument('source'); a.add_argument('target')
    a = sub.add_parser('verify'); a.add_argument('path')
    args = p.parse_args()
    try:
        if args.action == 'pack':
            pack(args.source, args.target)
        version, size, digest = verify(args.target if args.action == 'pack' else args.path)
        print(f'PASS: enhanced Djinn v{version}, {size} bytes, SHA-256 {digest}')
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        p.exit(1, f'FAIL: {exc}\n')

if __name__ == '__main__':
    main()
