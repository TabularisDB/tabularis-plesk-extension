#!/usr/bin/env python3
"""Build a self-contained Ubuntu 24.04 x86-64 extension from verified release inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import zipfile

from package import build, ROOT


def assemble(destination, bundle, wheels, origin=None):
    files = {}

    def add(name, data):
        if (name in files or name.startswith('/') or '..' in name.split('/') or '\\' in name
                or name.endswith(('.key', '.pem', '.map', '.pyc')) or '.env' in name.split('/')):
            raise ValueError(f'Unexpected runtime file {name}')
        files[name] = data

    for name in ('tabularis', 'driver/postgresql-plugin', 'driver/.tabularium', 'driver/LICENSE', 'NOTICES.txt'):
        path = bundle / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f'Missing runtime input {name}')
        add(name, path.read_bytes())
    for path in sorted((bundle / 'web').rglob('*')):
        if path.is_symlink():
            raise ValueError('Web assets may not be symlinks')
        if path.is_file():
            add(path.relative_to(bundle).as_posix(), path.read_bytes())
    if 'web/index.html' not in files:
        raise ValueError('Missing Web application')
    required = {line.split('sha256:')[1] for line in (ROOT / 'scripts/runtime-requirements.txt').read_text().splitlines()}
    for path in sorted(wheels.glob('*.whl')):
        required.remove(hashlib.sha256(path.read_bytes()).hexdigest())
        with zipfile.ZipFile(path) as wheel:
            for info in wheel.infolist():
                if not info.is_dir():
                    add('python/' + info.filename, wheel.read(info))
    if required:
        raise ValueError('Missing pinned Python wheels')
    manifest = {'origin': origin, 'files': {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}}
    files['bundle.json'] = json.dumps(manifest, sort_keys=True).encode()
    destination.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        archive = Path(temp) / 'standalone.zip'
        build(archive)
        with zipfile.ZipFile(archive, 'a') as package:
            for name, data in sorted(files.items()):
                entry = zipfile.ZipInfo('plib/runtime/' + name, date_time=(2026, 1, 1, 0, 0, 0))
                entry.external_attr = 0o100644 << 16
                package.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
        archive.replace(destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True, type=Path)
    parser.add_argument('--wheels', required=True, type=Path)
    parser.add_argument('--origin', help='Fixed lab/proxy HTTPS origin. Default is the panel hostname on 8443.')
    parser.add_argument('--output', type=Path, default=ROOT / 'dist/tabularis-0.2.0-linux-x86_64.zip')
    args = parser.parse_args()
    assemble(args.output, args.bundle, args.wheels, args.origin)
    print(hashlib.sha256(args.output.read_bytes()).hexdigest(), args.output)
