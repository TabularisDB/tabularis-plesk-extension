"""Stage an operator-pinned PostgreSQL driver for Web builds without built-in postgres."""
import hashlib
from pathlib import Path
import re

from .ai import private_directory, private_file, read_bounded, strict_json, trusted_file
from .policy import Denied


class PostgreSQLPlugin:
    def __init__(self, manifest, executable):
        self.manifest = manifest
        self.executable = executable

    @classmethod
    def load(cls, directory, digest):
        if directory is None and digest is None:
            return None
        try:
            root = Path(directory)
            manifest = read_bounded(trusted_file(str(root / '.tabularium')), 1024 * 1024)
            metadata = strict_json(manifest)
            if (not isinstance(metadata, dict) or metadata.get('kind') != 'driver'
                    or metadata.get('id') != 'postgresql' or metadata.get('executable') != 'postgresql-plugin'):
                raise ValueError()
            version = metadata.get('version', '')
            if not (re.fullmatch(r'[1-9]\d*\.\d+\.\d+', version) or
                    (re.fullmatch(r'1\.0\.0-rc\.\d+', version) and int(version.split('.')[-1]) >= 16)):
                raise ValueError()
            binary = read_bounded(trusted_file(str(root / 'postgresql-plugin')), 128 * 1024 * 1024)
            if not binary or not isinstance(digest, str) or hashlib.sha256(binary).hexdigest() != digest.lower():
                raise ValueError()
            return cls(manifest, binary)
        except (Denied, ValueError, TypeError, OSError, RecursionError):
            raise Denied('Invalid PostgreSQL plugin, permissions, version or SHA-256') from None

    def install(self, home, uid, gid, *, ai_installed):
        plugins = home / '.local/share/tabularis/plugins'
        if not ai_installed:
            for name in ('.local', '.local/share', '.local/share/tabularis', '.local/share/tabularis/plugins'):
                private_directory(home / name, uid, gid)
        destination = plugins / 'drivers/postgresql'
        private_directory(destination.parent, uid, gid)
        private_directory(destination, uid, gid)
        private_file(destination / '.tabularium', self.manifest, uid, gid)
        executable = destination / 'postgresql-plugin'
        private_file(executable, self.executable, uid, gid)
        executable.chmod(0o700)
