"""Bounded query history for authorized identities. Never archive a workspace home."""
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import time
from contextlib import closing

from .ai import private_directory, private_file
from .policy import Denied

MUTATIONS = {'api/v1/rpc/add_query_history_entry': 'add',
             'api/v1/rpc/delete_query_history_entry': 'delete',
             'api/v1/rpc/clear_query_history': 'clear'}


def scopes(grant):
    # Exclude only the transient session. Include actor, owner, endpoint and domain.
    return {f"provisioned-plesk-db-{db['id']}": hashlib.sha256(
        json.dumps([grant['identity'], db], sort_keys=True).encode()).hexdigest()
        for db in grant['databases']}


def mutation(operation, request, response):
    if not response.get('ok'):
        return None
    change = {'operation': operation, 'connection': request['connectionId']}
    if operation == 'add':
        row = response['data']
        if len(row['sql'].encode()) > 16384:
            return None
        change['entry'] = {key: row.get(key) for key in
                           ('id', 'sql', 'executedAt', 'executionTimeMs', 'status', 'rowsAffected', 'database')}
        # Native error text may contain parameter values and connection details.
        change['entry']['error'] = None
    if operation == 'delete':
        change['id'] = request['id']
    return change


class History:
    def __init__(self, directory, days):
        if type(days) is not int or not 0 <= days <= 365:
            raise Denied('Invalid history lifetime')
        self.days = days
        self.path = directory / 'entries.sqlite'
        directory.mkdir(mode=0o700, exist_ok=True)
        if directory.is_symlink() or directory.stat().st_uid != os.getuid() or directory.stat().st_mode & 0o077:
            raise Denied('Unsafe history directory')
        with closing(self.connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS entries (scope TEXT, id TEXT, stamp REAL, data TEXT, PRIMARY KEY(scope,id))')
            db.execute('CREATE INDEX IF NOT EXISTS expiry ON entries(stamp)')
        self.expire()

    def connect(self):
        db = sqlite3.connect(self.path)
        db.execute('PRAGMA secure_delete=ON')
        return db

    def expire(self):
        with closing(self.connect()) as db, db:
            db.execute('DELETE FROM entries WHERE stamp <= ?', (time.time() - self.days * 86400,))
        self.next_expiry = time.monotonic() + 3600

    def apply(self, workspace, change):
        scope = workspace['history'].get(change['connection'])
        if not scope or not workspace['ready'] or workspace['cancelled'].is_set():
            raise Denied('Unavailable history scope')
        if not self.days:
            return
        with closing(self.connect()) as db, db:
            if change['operation'] == 'clear':
                db.execute('DELETE FROM entries WHERE scope=?', (scope,))
            elif change['operation'] == 'delete':
                db.execute('DELETE FROM entries WHERE scope=? AND id=?', (scope, change['id']))
            elif change['operation'] == 'add':
                row = change['entry']
                if (not all(isinstance(row[k], str) for k in ('id', 'executedAt', 'sql', 'status'))
                        or row['status'] not in ('success', 'error') or row.get('error') is not None
                        or len(row['sql'].encode()) > 16384
                        or (row.get('database') is not None and not isinstance(row['database'], str))
                        or (row.get('executionTimeMs') is not None and not math.isfinite(row['executionTimeMs']))
                        or (row.get('rowsAffected') is not None and type(row['rowsAffected']) is not int)):
                    raise Denied('Invalid history entry')
                data = json.dumps(row, ensure_ascii=False, allow_nan=False)
                if len(data.encode()) > 32768:
                    return
                db.execute('INSERT OR REPLACE INTO entries VALUES (?,?,?,?)', (scope, row['id'], time.time(), data))
                db.execute('DELETE FROM entries WHERE rowid IN (SELECT rowid FROM entries WHERE scope=? '
                           'ORDER BY stamp DESC, rowid DESC LIMIT -1 OFFSET 100)', (scope,))
            else:
                raise Denied('Invalid history operation')

    def restore(self, home, workspace, uid, gid, *, ai_installed):
        if not self.days:
            return
        # Called before spawning the runtime. Never read a path supplied by a child.
        config = home / '.config/tabularis'
        if not ai_installed:
            private_directory(home / '.config', uid, gid)
            private_directory(config, uid, gid)
        directory = config / 'query_history'
        private_directory(directory, uid, gid)
        with closing(self.connect()) as db:
            for connection, scope in workspace['history'].items():
                rows = db.execute('SELECT data FROM entries WHERE scope=? AND stamp>? ORDER BY stamp DESC, rowid DESC',
                                  (scope, time.time() - self.days * 86400))
                data = [row[0] for row in rows]
                if data:
                    private_file(directory / (connection + '.json'), ('[' + ','.join(data) + ']').encode(), uid, gid)
