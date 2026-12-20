from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import common
from tabularis_plesk.history import History, mutation, scopes
from tabularis_plesk.policy import Denied
from test_policy import grant

CONNECTION = 'provisioned-plesk-db-1'


def workspace(value):
    return {'ready': True, 'cancelled': threading.Event(), 'history': scopes(value)}


def entry(identifier, sql='SELECT 1'):
    return mutation('add', {'connectionId': CONNECTION}, {'ok': True, 'data': {
        'id': str(identifier), 'sql': sql, 'status': 'success', 'executedAt': '2026-12-20T01:00:00Z',
        'error': 'never persist raw error text'}})


class HistoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.history = History(self.root / 'history', 30)
        self.first = workspace(grant())

    def restore(self, session):
        with tempfile.TemporaryDirectory() as home:
            self.history.restore(Path(home), session, os.getuid(), os.getgid(), ai_installed=False)
            path = Path(home) / '.config/tabularis/query_history' / (CONNECTION + '.json')
            if not path.exists():
                return []
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            return json.loads(path.read_text())

    def test_isolation_relogin_delete_clear_and_revocation(self):
        self.history.apply(self.first, entry(1))
        self.history.apply(self.first, entry(2))
        value = grant()
        value['session'] = 'b' * 64
        second = workspace(value)
        self.history = History(self.root / 'history', 30)
        self.assertEqual([x['id'] for x in self.restore(second)], ['2', '1'])
        self.assertIsNone(self.restore(second)[0]['error'])
        for key in ('owner', 'domain_id', 'server_id', 'host', 'name'):
            db = dict(value['databases'][0], **{key: 'changed'})
            self.assertFalse(self.restore(workspace(dict(value, databases=[db]))))
        self.assertFalse(self.restore(workspace(dict(value, identity='other'))))
        self.history.apply(second, {'connection': CONNECTION, 'operation': 'delete', 'id': '1'})
        self.assertEqual([x['id'] for x in self.restore(self.first)], ['2'])
        self.history.apply(second, {'connection': CONNECTION, 'operation': 'clear'})
        self.assertFalse(self.restore(self.first))
        with self.assertRaises(Denied):
            self.history.apply(second, {**entry(1), 'connection': 'unrelated'})
        second['cancelled'].set()
        with self.assertRaises(Denied):
            self.history.apply(second, entry(1))

    def test_concurrent_tenants_same_connection_id(self):
        tenants = [workspace(dict(grant(), identity=f'client:{i}:user:1:actor:')) for i in range(16)]
        def write(index):
            tenant = index % len(tenants)
            self.history.apply(tenants[tenant], entry(index, f'SELECT {tenant}'))
        with ThreadPoolExecutor(max_workers=12) as pool:
            list(pool.map(write, range(320)))
        for i, tenant in enumerate(tenants):
            rows = self.restore(tenant)
            self.assertEqual(len(rows), 20)
            self.assertEqual({row['sql'] for row in rows}, {f'SELECT {i}'})

    def test_expiration_bounds_and_disable(self):
        self.assertIsNone(entry(1, 'a' * 16385))
        for i in range(105):
            self.history.apply(self.first, entry(i))
        self.assertEqual(len(self.restore(self.first)), 100)
        with patch('tabularis_plesk.history.time.time', return_value=20000000000):
            self.history.expire()
        self.assertFalse(self.restore(self.first))
        self.history.apply(self.first, entry(2))
        disabled = History(self.root / 'history', 0)
        disabled.apply(self.first, entry(3))
        with closing(disabled.connect()) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM entries').fetchone()[0], 0)
