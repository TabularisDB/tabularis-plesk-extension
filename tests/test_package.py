import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("package", ROOT / "scripts/package.py")
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)


class PackageTests(unittest.TestCase):
    def test_package_is_reproducible_and_contains_only_installable_files(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second = (Path(directory) / name for name in ("a.zip", "b.zip"))
            self.assertEqual(package.build(first), package.build(second))
            with zipfile.ZipFile(first) as archive:
                self.assertIn("meta.xml", archive.namelist())
                self.assertIn("htdocs/index.php", archive.namelist())
                self.assertIn("plib/scripts/pre-install.php", archive.namelist())
                self.assertNotIn("AGENTS.md", archive.namelist())
                self.assertFalse(any("__pycache__" in name or name.endswith(".key") for name in archive.namelist()))

    def test_catalog_metadata_and_lifecycle_are_in_the_deployed_locations(self):
        import struct
        from xml.etree import ElementTree
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'catalog.zip'
            package.build(path)
            with zipfile.ZipFile(path) as archive:
                manifest = ElementTree.fromstring(archive.read('meta.xml'))
                version = manifest.findtext('version')
                self.assertEqual(version, '0.2.0')
                for url in ('support_url', 'privacy_policy_url', 'help_url'):
                    self.assertTrue(manifest.findtext(url).startswith('https://'))
                for name in ('DESCRIPTION.md', 'CHANGES.md', 'plib/LICENSE', 'plib/PRIVACY.txt',
                             'plib/scripts/pre-install.php', 'plib/scripts/post-install.php',
                             'plib/scripts/pre-uninstall.php', 'plib/install.py'):
                    self.assertTrue(archive.read(name))
                for name in ('CHANGES.md', 'plib/scripts/post-install.php', 'plib/install.py'):
                    self.assertIn(version.encode(), archive.read(name))
                self.assertEqual(archive.read('plib/LICENSE'), (ROOT / 'LICENSE').read_bytes())
                self.assertTrue(archive.getinfo('sbin/tabularis-service').external_attr >> 16 & 0o111)
                images = {f'icons/{n}x{n}.png': (n, n) for n in (32, 64)}
                images.update({f'screenshots/{i}.png': (1024, 768) for i in range(1, 4)})
                for filename, size in images.items():
                    data = archive.read('_meta/' + filename)
                    self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
                    self.assertEqual(struct.unpack('>II', data[16:24]), size)
