import argparse
import io
import importlib.util
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import AsyncMock, Mock

import common
from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer
from tabularis_plesk.broker import Supervisor
from tabularis_plesk.gateway import Gateway
from tabularis_plesk.policy import Denied
from test_policy import grant, signed

spec = importlib.util.spec_from_file_location('install', Path(__file__).resolve().parents[1] / 'scripts/install.py')
install = importlib.util.module_from_spec(spec)
spec.loader.exec_module(install)


class CapacityTests(unittest.TestCase):
    def test_defaults_upgrades_and_bounds(self):
        defaults = dict(max_workspaces=8, idle_seconds=900, upload_mib=64, max_uploads=2)
        args = argparse.Namespace(**dict.fromkeys(defaults))
        self.assertEqual(install.limits(args, {}), defaults)
        previous = dict(max_workspaces=120, idle_seconds=7200, upload_mib=512, max_uploads=3)
        self.assertEqual(install.limits(args, previous), previous)
        args.idle_seconds = 1800
        self.assertEqual(install.limits(args, previous), {**previous, 'idle_seconds': 1800})
        for key, maximum in zip(defaults, (256, 86400, 512, 8)):
            for bad in (0, True, maximum + 1):
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    install.limits(argparse.Namespace(**{**defaults, key: bad}), {})

    def test_capacity_sweep_reclaims_only_dead_or_idle_workspaces(self):
        supervisor = Supervisor.__new__(Supervisor)
        supervisor.key = b'private-key'
        supervisor.lock = threading.RLock()
        supervisor.config = {'max_workspaces': 3, 'idle_seconds': 900}
        supervisor.workspaces = {}
        for name, age, status in [('active', 1, None), ('dead', 1, 0), ('idle', 901, None)]:
            process = Mock()
            process.poll.return_value = status
            supervisor.workspaces[name] = dict(process=process, session=name, used=time.monotonic() - age)
        supervisor.stop = Mock(side_effect=supervisor.workspaces.pop)
        supervisor.state = Path('/unused/workspaces')
        supervisor.validate_catalogue = Mock(side_effect=Denied('admitted to validation'))
        envelope = signed({**grant(), 'issued_at': time.time(), 'expires_at': time.time() + 10})
        with self.assertRaisesRegex(Denied, 'admitted to validation'):
            supervisor.acquire(envelope)
        self.assertEqual(list(supervisor.workspaces), ['active'])
        supervisor.config['max_workspaces'] = 1
        with self.assertRaisesRegex(Denied, 'capacity'):
            supervisor.acquire(envelope)


class TransferTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        key = Path(directory.name) / 'callback'
        key.write_text('test')
        self.gateway = Gateway({'callback_key': str(key), 'upload_mib': 2, 'max_uploads': 1})
        self.gateway.revalidate = AsyncMock()
        self.received = []

        async def receive(request):
            self.received.append(await request.read())
            return web.Response(status=201)

        upstream = web.Application(client_max_size=4 * 1024 * 1024)
        upstream.router.add_post('/upload', receive)
        server = TestServer(upstream)
        await server.start_server()
        self.addAsyncCleanup(server.close)
        self.client = self.gateway.client = ClientSession()
        self.addAsyncCleanup(self.client.close)

        async def forward(request):
            return await self.gateway.http(request, str(server.make_url('/upload')), {}, 'a' * 32)

        app = web.Application()
        app.router.add_post('/{tail:.*}', forward)
        self.proxy = TestServer(app)
        await self.proxy.start_server()
        self.addAsyncCleanup(self.proxy.close)

    async def submit(self, tail, data):
        if isinstance(data, bytes):
            data = io.BytesIO(data)
        async with self.client.post(self.proxy.make_url('/api/v1/' + tail), data=data) as result:
            return result.status

    async def test_only_exact_transfer_routes_allow_large_bodies(self):
        data = b'a' * (2 * 1024 * 1024)
        for path in ('uploads', 'uploads/blobs'):
            self.assertEqual(await self.submit(path, data), 201)
        for path in ('rpc', 'uploads/connection-icons', 'uploads/other'):
            self.assertEqual(await self.submit(path, data), 413)
        self.assertEqual(self.received, [data, data])
        self.assertEqual(self.gateway.revalidate.await_count, 2)

    async def test_content_length_and_chunked_limit(self):
        data = b'a' * (2 * 1024 * 1024)

        async def chunks():
            yield data
            yield b'x'

        self.assertEqual(await self.submit('uploads', data + b'x'), 413)
        self.assertEqual(await self.submit('uploads', chunks()), 413)
        self.assertEqual(self.received, [])

    async def test_revocation_and_capacity_do_not_forward_partial_files(self):
        async with self.gateway.uploads:
            self.assertEqual(await self.submit('uploads', b'bytes'), 429)
        self.gateway.revalidate.side_effect = web.HTTPForbidden()
        self.assertEqual(await self.submit('uploads', b'bytes'), 403)
        self.assertEqual(self.received, [])
        self.assertFalse(self.gateway.uploads.locked())


class PreparedSetupTests(unittest.TestCase):
    def test_prepared_setup_requires_private_file_and_validated_keys(self):
        import json
        from unittest.mock import patch
        setup = dict(binary='/opt/tabularis', sha256='a' * 64, web_root='/opt/web',
                     public_origin='https://panel.test', trusted_panel_proxies=['127.0.0.1'], idle_seconds=1800)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'setup.json'
            path.write_text(json.dumps(setup))
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                install.prepared_options(path)
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                install.prepared_options(path)
            with patch.object(install, 'root_owned', return_value=path):
                options = install.prepared_options(path)
                self.assertIn('--trusted-panel-proxy=127.0.0.1', options)
                self.assertIn('--idle-seconds=1800', options)
                for extra in ({'binary': 'relative'}, {'idle_seconds': True}, {'ai_config_file': '/tmp/operator'},
                              {'postgresql_plugin_dir': '/opt/driver'}, {'trusted_panel_proxies': ['*']}):
                    path.write_text(json.dumps({**setup, **extra}))
                    with self.assertRaises(ValueError):
                        install.prepared_options(path)

    def test_upgrade_preserves_pins_and_proxy_configuration(self):
        import json
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'config.json'
            path.write_text(json.dumps(dict(binary='/opt/tabularis', binary_sha256='a' * 64,
                                            web_root='/opt/web', public_origin='https://panel.test',
                                            trusted_panel_proxies=['::1'])))
            path.chmod(0o600)
            with patch.object(install, 'root_owned', return_value=path):
                options = install.prepared_options(path)
                self.assertIn('--sha256=' + 'a' * 64, options)
                self.assertIn('--trusted-panel-proxy=::1', options)
