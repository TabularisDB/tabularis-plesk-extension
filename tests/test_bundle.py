import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import install


class BundleTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.files = {'tabularis': b'binary', 'driver/postgresql-plugin': b'plugin', 'web/index.html': b'UI'}
        hashes = {}
        for name, data in self.files.items():
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
            hashes[name] = hashlib.sha256(data).hexdigest()
        self.manifest = {'files': hashes, 'origin': None}
        (self.root / 'bundle.json').write_text(json.dumps(self.manifest))
        ownership = patch.object(install, 'root_owned', side_effect=lambda path: path)
        ownership.start()
        self.addCleanup(ownership.stop)

    def test_exact_manifest_and_rejection_of_modifications(self):
        self.assertEqual(install.verify_bundle(self.root), self.manifest)
        path = self.root / 'web/index.html'
        path.write_text('changed')
        with self.assertRaises(ValueError):
            install.verify_bundle(self.root)
        path.unlink()
        with self.assertRaises(ValueError):
            install.verify_bundle(self.root)
        path.write_bytes(self.files['web/index.html'])
        extra = self.root / 'extra'
        extra.write_text('extra')
        with self.assertRaises(ValueError):
            install.verify_bundle(self.root)
        extra.unlink()
        extra.symlink_to(path)
        with self.assertRaises(ValueError):
            install.verify_bundle(self.root)

    def test_automatic_panel_and_preserved_proxy_settings(self):
        with patch.object(install.socket, 'getfqdn', return_value='Panel.Example.test'):
            options = install.bundled_options(self.root, self.manifest, {})
        self.assertIn('--public-origin=https://panel.example.test:8443', options)
        self.assertIn('--sha256=' + self.manifest['files']['tabularis'], options)
        self.assertIn('--postgresql-sha256=' + self.manifest['files']['driver/postgresql-plugin'], options)
        self.manifest['origin'] = 'https://other.example.test'
        saved = {'public_origin': 'https://custom.example.test', 'trusted_panel_proxies': ['192.0.2.1']}
        options = install.bundled_options(self.root, self.manifest, saved)
        self.assertIn('--public-origin=https://custom.example.test', options)
        self.assertIn('--trusted-panel-proxy=192.0.2.1', options)
