#!/usr/bin/env python3
"""Configure a previously installed Plesk extension with a verified local runtime."""
import argparse
import hashlib
import ipaddress
import re
import grp
import json
import os
from pathlib import Path
import pwd
import secrets
import subprocess
import sys
import tempfile
import time
import platform
import socket
from urllib.parse import urlsplit

MODULE = Path('/usr/local/psa/admin/plib/modules/tabularis')
VARIABLE = Path('/usr/local/psa/var/modules/tabularis')
CONFIG = Path('/etc/tabularis-plesk')


def write(path, content, mode=0o600, group=0):
    descriptor, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            stream.write(content)
            os.fchown(stream.fileno(), 0, group)
            os.fchmod(stream.fileno(), mode)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def root_owned(path):
    path = path.resolve(strict=True)
    for item in (path, *path.parents):
        info = item.stat()
        if info.st_uid != 0 or info.st_mode & 0o022:
            raise ValueError('Runtime files and their parents must be root-owned and not writable by others')
    return path


def proxy_map(addresses):
    addresses = [str(ipaddress.ip_address(value)) for value in addresses]
    lines = ['map "$remote_addr|$http_x_forwarded_for" $tabularis_client_ip {',
             '    default $remote_addr;']
    if addresses:
        trusted = '|'.join(re.escape(value) for value in addresses)
        lines.append('    ~^(?:' + trusted + r')\|(?<tabularis_forwarded_ip>[0-9a-fA-F:.]+)$ $tabularis_forwarded_ip;')
    return '\n'.join(lines + ['}', ''])


def limits(args, previous):
    result = {}
    for key, default, minimum, maximum in (
        ('max_workspaces', 8, 1, 256),
        ('idle_seconds', 900, 60, 86400),
        ('upload_mib', 64, 1, 512),
        ('max_uploads', 2, 1, 8),
    ):
        value = getattr(args, key)
        if value is None:
            value = previous.get(key, default)
        if type(value) is not int or not minimum <= value <= maximum:
            raise ValueError(f"--{key.replace('_', '-')} must be between {minimum} and {maximum}")
        result[key] = value
    return result


def prepared_options(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError('setup.json must be a private regular file')
    setup = json.loads(root_owned(path).read_text())
    if path.name == 'config.json':
        # Reapply an existing installation on upgrade, retaining its exact proxy list.
        return ['--binary=' + setup['binary'], '--sha256=' + setup['binary_sha256'],
                '--web-root=' + setup['web_root'], '--public-origin=' + setup['public_origin']] + [
                    f'--trusted-panel-proxy={ipaddress.ip_address(ip)}' for ip in setup['trusted_panel_proxies']]
    required = {'binary', 'web_root', 'public_origin', 'sha256'}
    plugin = {'postgresql_plugin_dir', 'postgresql_sha256'}
    if isinstance(setup, dict) and plugin & setup.keys():
        required.update(plugin)
    optional = {'max_workspaces', 'idle_seconds', 'upload_mib', 'max_uploads', 'history_days'}
    if not isinstance(setup, dict) or not required <= setup.keys() or setup.keys() - required - optional - {'trusted_panel_proxies'}:
        raise ValueError('Invalid prepared runtime settings')
    if any(type(setup[key]) is not str for key in required) or any(type(setup[k]) is not int for k in optional & setup.keys()):
        raise ValueError('Invalid prepared runtime setting type')
    if not all(Path(setup[k]).is_absolute() for k in ('binary', 'web_root')):
        raise ValueError('Use absolute runtime paths')
    proxies = setup.pop('trusted_panel_proxies', [])
    if not isinstance(proxies, list) or not all(isinstance(value, str) for value in proxies):
        raise ValueError('Expected a list of trusted proxy addresses')
    return [f"--{key.replace('_', '-')}={value}" for key, value in setup.items()] + [
        f'--trusted-panel-proxy={ipaddress.ip_address(address)}' for address in proxies]


def verify_bundle(directory):
    manifest = json.loads(root_owned(directory / 'bundle.json').read_text())
    actual = {}
    for path in directory.rglob('*'):
        if path.is_symlink():
            raise ValueError('Unexpected runtime symlink')
        root_owned(path)
        if path.is_file() and path != directory / 'bundle.json':
            actual[path.relative_to(directory).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != manifest['files']:
        raise ValueError('Incomplete or modified runtime bundle')
    return manifest


def bundled_options(directory, manifest, previous):
    origin = previous.get('public_origin') or manifest['origin'] or 'https://' + socket.getfqdn().lower() + ':8443'
    return ['--binary=' + str(directory / 'tabularis'), '--sha256=' + manifest['files']['tabularis'],
            '--web-root=' + str(directory / 'web'), '--public-origin=' + origin,
            '--postgresql-plugin-dir=' + str(directory / 'driver'),
            '--postgresql-sha256=' + manifest['files']['driver/postgresql-plugin']] + [
                f'--trusted-panel-proxy={ipaddress.ip_address(ip)}' for ip in previous.get('trusted_panel_proxies', [])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--web-root', type=Path, required=True)
    parser.add_argument('--public-origin', required=True)
    parser.add_argument('--postgresql-plugin-dir', type=Path, help='Root-owned PostgreSQL plugin directory')
    parser.add_argument('--postgresql-sha256', help='SHA-256 of the postgresql-plugin executable')
    parser.add_argument('--history-days', type=int, help='History lifetime (0 disables storage, default 30)')
    parser.add_argument('--max-workspaces', type=int, help='Concurrent workspaces (1-256, default 8)')
    parser.add_argument('--idle-seconds', type=int, help='Idle lifetime (60-86400, default 900)')
    parser.add_argument('--upload-mib', type=int, help='File transfer limit (1-512 MiB, default 64)')
    parser.add_argument('--max-uploads', type=int, help='Concurrent file uploads (1-8, default 2)')
    ai = parser.add_mutually_exclusive_group()
    ai.add_argument('--ai-config-file', type=Path,
                    help='Root-only operator JSON for scoped SQL assistance; disabled on new installs by default')
    ai.add_argument('--disable-ai', action='store_true', help='Remove a previously enabled AI integration')
    parser.add_argument('--trusted-panel-proxy', action='append', default=[],
                        help='Exact trusted reverse-proxy IP; pair with Plesk panel realIpFrom')
    if os.geteuid() != 0:
        parser.error('Run the installer as root on the Plesk server')
    if sys.version_info < (3, 10):
        parser.error('Python 3.10 or newer is required')
    previous = json.loads((CONFIG / 'config.json').read_text()) if (CONFIG / 'config.json').exists() else {}
    runtime = (MODULE / 'runtime').resolve()
    bundle = None
    if runtime.exists():
        if sys.version_info[:2] != (3, 12) or platform.machine() != 'x86_64':
            parser.error('This package requires x86-64 Linux with CPython 3.12. Use the slim edition on other hosts.')
        bundle = verify_bundle(runtime)
        (runtime / 'tabularis').chmod(0o755)
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(runtime / 'python'))
    import aiohttp  # Validate the selected Python dependencies before configuring services.
    options = sys.argv[1:]
    if options == ['--prepared']:
        try:
            path = CONFIG / 'setup.json'
            if bundle and not path.exists():
                options = bundled_options(runtime, bundle, previous)
            else:
                if not path.exists() and (VARIABLE / 'configured').exists():
                    path = CONFIG / 'config.json'
                options = prepared_options(path)
        except (OSError, ValueError, KeyError, TypeError):
            parser.error('Invalid prepared configuration. Check ownership, permissions and settings.')
    args = parser.parse_args(options)
    days = args.history_days if args.history_days is not None else previous.get('history_days', 30)
    if type(days) is not int or not 0 <= days <= 365:
        parser.error('--history-days must be between 0 and 365')
    try:
        capacity = limits(args, previous)
    except ValueError as error:
        parser.error(str(error))
    forwarded_map = proxy_map(args.trusted_panel_proxy)
    origin = urlsplit(args.public_origin)
    if origin.scheme != 'https' or not origin.netloc or origin.path not in ('', '/') or origin.query or origin.fragment or origin.username:
        parser.error('--public-origin must be the exact HTTPS origin used by the browser')
    if any(character.isspace() or character in '{};$"' for character in origin.netloc):
        parser.error('Invalid origin hostname')
    binary, web_root = root_owned(args.binary), root_owned(args.web_root)
    for asset in web_root.rglob('*'):
        if asset.is_symlink():
            parser.error('The Web UI build must not contain symlinks')
        root_owned(asset)
    if hashlib.sha256(binary.read_bytes()).hexdigest() != args.sha256.lower():
        parser.error('The runtime SHA-256 does not match')
    if not (web_root / 'index.html').is_file() or not (MODULE / 'broker').is_dir():
        parser.error('Install the extension ZIP and provide a complete Web UI build first')
    help_output = subprocess.run([str(binary), 'web', '--help'], capture_output=True, text=True, check=True).stdout
    if '--base-path' not in help_output or '--connection-mode' not in help_output:
        parser.error('The pinned runtime lacks required base-path or managed-only support')
    plugin = {}
    if args.postgresql_plugin_dir is not None or args.postgresql_sha256 is not None:
        if not args.postgresql_plugin_dir or not args.postgresql_sha256:
            parser.error('Supply both --postgresql-plugin-dir and --postgresql-sha256')
        plugin = {'postgresql_plugin_dir': str(args.postgresql_plugin_dir), 'postgresql_sha256': args.postgresql_sha256}
    elif 'postgresql_plugin_dir' in previous:
        plugin = {key: previous[key] for key in ('postgresql_plugin_dir', 'postgresql_sha256')}
    if plugin:
        sys.path.insert(0, str(MODULE / 'broker'))
        from tabularis_plesk.postgresql import PostgreSQLPlugin
        from tabularis_plesk.policy import Denied
        try:
            PostgreSQLPlugin.load(plugin['postgresql_plugin_dir'], plugin['postgresql_sha256'])
        except Denied as error:
            parser.error(str(error))
    ai_file = None if args.disable_ai else args.ai_config_file or previous.get('ai_config_file')
    if ai_file is not None:
        if 'TABULARIS_WEB_AI_CONFIG_FILE' not in help_output:
            parser.error('The pinned runtime lacks scoped AI configuration support')
        sys.path.insert(0, str(MODULE / 'broker'))
        from tabularis_plesk.ai import ManagedAI
        from tabularis_plesk.policy import Denied
        try:
            ManagedAI.load(str(ai_file))
        except Denied as error:
            parser.error(str(error))
    try:
        gateway = pwd.getpwnam('tabularis-gateway')
    except KeyError:
        subprocess.run(['useradd', '--system', '--user-group', '--no-create-home', '--shell', '/usr/sbin/nologin',
                        'tabularis-gateway'], check=True)
        gateway = pwd.getpwnam('tabularis-gateway')
    panel = pwd.getpwnam('psaadm')
    grp.getgrnam('sw-cp-server')
    CONFIG.mkdir(mode=0o755, exist_ok=True)
    VARIABLE.mkdir(mode=0o750, exist_ok=True)
    os.chown(VARIABLE, 0, panel.pw_gid)
    os.chmod(VARIABLE, 0o750)
    for name in ('grant.key', 'callback.key'):
        if not (VARIABLE / name).exists():
            write(VARIABLE / name, secrets.token_hex(48), mode=0o640, group=panel.pw_gid)
    write(CONFIG / 'callback.key', (VARIABLE / 'callback.key').read_text(), 0o640, gateway.pw_gid)
    settings = {'public_origin': args.public_origin.rstrip('/'), 'binary': str(binary), 'binary_sha256': args.sha256,
                'web_root': str(web_root), 'state_dir': '/var/lib/tabularis-plesk/workspaces',
                'grant_key': str(VARIABLE / 'grant.key'), 'callback_key': str(CONFIG / 'callback.key'),
                'broker_socket': '/run/tabularis-broker/control.sock',
                'gateway_socket': '/run/tabularis-gateway/http.sock',
                'auth_socket': '/run/tabularis-auth.sock', **capacity, **plugin,
                'workspace_memory_mb': 8192, 'history_days': days,
                'trusted_panel_proxies': args.trusted_panel_proxy,
                'plesk_php': '/usr/local/psa/admin/bin/php', 'credential_helper': str(MODULE / 'credentials.php')}
    if ai_file is not None:
        settings['ai_config_file'] = str(ai_file)
    if previous:
        if previous != settings:
            write(CONFIG / 'config.previous.json', json.dumps(previous, indent=2))
    write(CONFIG / 'config.json', json.dumps(settings, indent=2))
    public = {name: settings[name] for name in ('public_origin', 'callback_key', 'broker_socket', 'gateway_socket', 'auth_socket',
                                               'upload_mib', 'max_uploads')}
    write(CONFIG / 'gateway.json', json.dumps(public, indent=2), 0o640, gateway.pw_gid)
    module_path = str(MODULE / 'broker')
    gateway_modules = module_path + (':' + str(runtime / 'python') if bundle else '')
    broker_unit = f'''[Unit]
Description=Tabularis Plesk workspace broker
After=network.target sw-engine.service
[Service]
Type=simple
Environment=PYTHONPATH={module_path}
ExecStart=/usr/bin/python3 -m tabularis_plesk.broker
RuntimeDirectory=tabularis-broker
RuntimeDirectoryMode=0755
UMask=0077
Restart=on-failure
RestartSec=5
TimeoutStopSec=120
KillMode=control-group
TasksMax={max(2048, 128 * capacity['max_workspaces'] + 256)}
[Install]
WantedBy=multi-user.target
'''
    gateway_unit = f'''[Unit]
Description=Tabularis Plesk authenticated gateway
After=tabularis-broker.service sw-cp-server.service
Requires=tabularis-broker.service
[Service]
User=tabularis-gateway
Group=sw-cp-server
SupplementaryGroups=tabularis-gateway
Environment=PYTHONPATH={gateway_modules}
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart=/usr/bin/python3 -m tabularis_plesk.gateway
RuntimeDirectory=tabularis-gateway
RuntimeDirectoryMode=0750
UMask=0007
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/run/tabularis-gateway
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
MemoryMax=512M
TasksMax=128
[Install]
WantedBy=multi-user.target
'''
    write(Path('/etc/systemd/system/tabularis-broker.service'), broker_unit, 0o644)
    write(Path('/etc/systemd/system/tabularis-gateway.service'), gateway_unit, 0o644)
    nginx = '''# Managed by Tabularis. This private server is reachable only over a local socket.
server {
    listen unix:/run/tabularis-auth.sock;
    server_name localhost;
    access_log off;
    location = /authorize {
        include /etc/sw-cp-server/fastcgi_params;
        fastcgi_pass unix:/var/run/sw-engine.sock;
        fastcgi_param SCRIPT_FILENAME /usr/local/psa/admin/htdocs/modules/tabularis/index.php;
        fastcgi_param SCRIPT_NAME /modules/tabularis/index.php;
        fastcgi_param REQUEST_URI /modules/tabularis/index.php/index/authorize;
        fastcgi_param PATH_INFO /index/authorize;
        fastcgi_param REMOTE_ADDR $http_x_tabularis_client_ip;
        fastcgi_param HTTPS on;
        fastcgi_param SERVER_PORT 8443;
        fastcgi_param HTTP_X_TABULARIS_CALLBACK $http_x_tabularis_callback;
    }
    location / { return 404; }
}
'''
    location = '''# Managed by Tabularis. Uses the panel's HTTPS certificate and origin.
location ^~ /tabularis/ {
    if ($scheme != https) { return 403; }
    proxy_pass http://unix:/run/tabularis-gateway/http.sock:;
    proxy_http_version 1.1;
    proxy_set_header Host $http_host;
    proxy_set_header X-Real-IP $tabularis_client_ip;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_buffering off;
    proxy_read_timeout 3600s;
    proxy_request_buffering off;
    client_max_body_size @UPLOAD_MIB@m;
    access_log off;
}
'''
    write(Path('/etc/sw-cp-server/conf.d/tabularis.conf'), forwarded_map + nginx, 0o644)
    write(Path('/etc/sw-cp-server/conf.d/tabularis_plesk.inc'), location.replace('@UPLOAD_MIB@', str(capacity['upload_mib'])), 0o644)
    subprocess.run(['/usr/sbin/sw-cp-serverd', '-t', '-c', '/etc/sw-cp-server/config'], check=True)
    subprocess.run(['systemctl', 'daemon-reload'], check=True)
    subprocess.run(['systemctl', 'reload', 'sw-cp-server'], check=True)
    subprocess.run(['systemctl', 'enable', '--now', 'tabularis-broker', 'tabularis-gateway'], check=True)
    subprocess.run(['systemctl', 'restart', 'tabularis-broker', 'tabularis-gateway'], check=True)
    # Type=simple can report success before either server starts listening.
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if Path(settings['broker_socket']).is_socket():
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as probe:
                probe.settimeout(1)
                try:
                    probe.connect(settings['gateway_socket'])
                    probe.sendall(b'GET / HTTP/1.0\r\nHost: localhost\r\n\r\n')
                    if probe.recv(64).startswith(b'HTTP/'):
                        break
                except OSError:
                    pass
        time.sleep(0.1)
    else:
        parser.error('Tabularis services failed to start. Check the broker and gateway journals.')
    write(VARIABLE / 'configured', '0.2.0\n', 0o640, panel.pw_gid)
    print('Tabularis services configured. Open Tabularis from the Plesk navigation.')


if __name__ == '__main__':
    main()
