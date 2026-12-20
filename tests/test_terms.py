from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock

import common
from aiohttp import ClientSession, DummyCookieJar, web
from aiohttp.test_utils import TestServer
from tabularis_plesk.gateway import Gateway


class LaunchTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        key = Path(directory.name) / 'callback'
        key.write_text('test-only')
        self.gateway = Gateway({'callback_key': str(key)})
        self.gateway.authorize = AsyncMock(return_value=({}, 'a' * 32))
        self.gateway.broker = AsyncMock(return_value={
            'id': 'a' * 32, 'port': 1, 'connections': {'plesk-db-7': 'db7'}})
        app = web.Application()
        app.router.add_route('*', '/tabularis/open/{database:[0-9]+}', self.gateway.handle)
        app.router.add_get('/tabularis/w/{workspace}/healthz', self.gateway.handle)
        self.server = TestServer(app)
        await self.server.start_server()
        self.addAsyncCleanup(self.server.close)
        self.client = ClientSession(cookie_jar=DummyCookieJar())
        self.addAsyncCleanup(self.client.close)
        self.launch = self.server.make_url('/tabularis/open/7')

    async def test_native_launch_requires_acknowledgment_before_acquire(self):
        async with self.client.get(self.launch) as response:
            self.assertEqual(response.status, 200)
            page = await response.text()
            self.assertIn('Apache License', page)
            self.assertIn('Privacy notice', page)
            self.assertIn('no-store', response.headers['Cache-Control'])
        async with self.client.post(self.launch, data={'accept': 'no'}) as response:
            self.assertEqual(response.status, 400)
        async with self.client.post(self.launch, data={'accept': 'yes'}, allow_redirects=False) as response:
            self.assertEqual(response.status, 303)
            cookie = response.cookies['tabularis_terms']
            self.assertTrue(cookie['secure'] and cookie['httponly'])
            self.assertEqual(cookie['path'], '/tabularis/')
            self.assertEqual(cookie['samesite'], 'Strict')
        self.gateway.broker.assert_not_awaited()
        async with self.client.get(self.launch, cookies={'tabularis_terms': cookie.value},
                                   allow_redirects=False) as response:
            self.assertEqual(response.status, 303)
            self.assertTrue(response.headers['Location'].endswith('/connections/db7/editor'))
        self.gateway.broker.assert_awaited_once()

    async def test_direct_and_cross_session_requests_fail_before_acquire(self):
        url = self.server.make_url('/tabularis/w/' + 'a' * 32 + '/healthz')
        for value in ('', 'invalid', self.gateway.terms.receipt('b' * 32)):
            async with self.client.get(url, cookies={'tabularis_terms': value}) as response:
                self.assertEqual(response.status, 403)
        self.gateway.authorize.side_effect = web.HTTPForbidden()
        async with self.client.get(self.launch, cookies={'tabularis_terms': self.gateway.terms.receipt('a' * 32)}) as response:
            self.assertEqual(response.status, 403)
        self.gateway.broker.assert_not_awaited()

    async def test_full_socket_pool_leaves_http_available(self):
        import asyncio
        self.gateway.sockets = asyncio.Semaphore(1)
        async with self.gateway.sockets:
            async with self.client.get(self.launch, headers={'Upgrade': 'websocket'}) as response:
                self.assertEqual(response.status, 503)
            async with self.client.get(self.launch) as response:
                self.assertEqual(response.status, 200)
