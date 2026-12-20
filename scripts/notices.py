"""Collect package attribution from the actual build dependency trees."""
import json
from pathlib import Path
import sys


def rust(metadata):
    nodes = {node['id']: node for node in metadata['resolve']['nodes']}
    packages = {p['id']: p for p in metadata['packages']}
    pending = [metadata['resolve']['root']]
    seen = set()
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        pkg = packages[key]
        yield pkg['name'], pkg['version'], pkg['license'], Path(pkg['manifest_path']).parent
        for dep in nodes[key]['deps']:
            if any(k['kind'] is None for k in dep['dep_kinds']):
                pending.append(dep['pkg'])


def notices(core, driver, web):
    dependencies = list(rust(core)) + list(rust(driver))
    for group in web.values():
        for package in group:
            for path in package['paths']:
                root = Path(path)
                version = json.loads((root / 'package.json').read_text())['version']
                dependencies.append((package['name'], version, package['license'], root))
    seen = set()
    for name, version, license_id, root in sorted(dependencies, key=lambda x: x[:2]):
        if (name, version) in seen:
            continue
        seen.add((name, version))
        print(f'\n## {name} {version} ({license_id or "review required"})')
        for path in sorted(root.iterdir()):
            if path.name.upper().startswith(('LICENSE', 'COPYING', 'NOTICE', 'LICENCE', 'UNLICENSE')) and path.is_file():
                print(path.read_text(errors='replace'))


if __name__ == '__main__':
    notices(*(json.loads(Path(path).read_text()) for path in sys.argv[1:]))
