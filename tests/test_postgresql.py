import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import common
from tabularis_plesk.policy import Denied
from tabularis_plesk.postgresql import PostgreSQLPlugin


class PostgreSQLPluginTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.manifest = dict(kind='driver', id='postgresql', version='1.0.0-rc.17', executable='postgresql-plugin')
        (self.root / '.tabularium').write_text(json.dumps(self.manifest))
        self.binary = self.root / 'postgresql-plugin'
        self.binary.write_bytes(b'fixture')
        self.digest = hashlib.sha256(self.binary.read_bytes()).hexdigest()

    def load(self):
        with patch('tabularis_plesk.postgresql.trusted_file', side_effect=Path):
            return PostgreSQLPlugin.load(str(self.root), self.digest)

    def test_pinned_snapshot_installs_only_expected_files(self):
        self.assertIsNone(PostgreSQLPlugin.load(None, None))
        snapshot = self.load()
        self.binary.write_bytes(b'changed')
        with self.assertRaises(Denied):
            self.load()
        for ai in (False, True):
            home = self.root / str(ai)
            home.mkdir()
            plugins = home / '.local/share/tabularis/plugins'
            if ai:
                (plugins / 'ai-assistant').mkdir(parents=True)
            snapshot.install(home, os.getuid(), os.getgid(), ai_installed=ai)
            driver = plugins / 'drivers/postgresql/postgresql-plugin'
            self.assertEqual(driver.read_bytes(), b'fixture')
            self.assertEqual(driver.stat().st_mode & 0o777, 0o700)
            with self.assertRaises(FileExistsError):
                snapshot.install(home, os.getuid(), os.getgid(), ai_installed=ai)

    def test_requires_trusted_path_and_compatible_manifest(self):
        with self.assertRaises(Denied):
            PostgreSQLPlugin.load(str(self.root), self.digest)
        for override in ({'kind': 'theme'}, {'id': 'postgres'}, {'executable': '../other'},
                         {'version': '1.0.0-rc.15'}, {'version': 'unknown'}):
            (self.root / '.tabularium').write_text(json.dumps({**self.manifest, **override}))
            with self.assertRaises(Denied):
                self.load()
