"""Single bot process, PostgreSQL persistence, one-time transactional JSON imports."""
import json
import logging
import os
import threading
import psycopg
from psycopg.types.json import Jsonb

_conn = None
_lock = threading.RLock()


def initialize_storage(dsn):
    global _conn
    _conn = psycopg.connect(dsn, autocommit=True, connect_timeout=10)
    if not _conn.execute('SELECT pg_try_advisory_lock(721834190256)').fetchone()[0]:
        _conn.close()
        raise RuntimeError('Another bot process owns the database lock')
    with _conn.transaction():
        _conn.execute('CREATE TABLE IF NOT EXISTS bot_schema (version integer PRIMARY KEY)')
        _conn.execute('INSERT INTO bot_schema VALUES (1) ON CONFLICT DO NOTHING')
        if _conn.execute('SELECT version FROM bot_schema').fetchall() != [(1,)]:
            raise RuntimeError('Unsupported database schema')
        _conn.execute('CREATE TABLE IF NOT EXISTS bot_imports (namespace text PRIMARY KEY, imported_at timestamptz NOT NULL DEFAULT now())')
        for table in ('users', 'payments', 'trials', 'bans', 'audit'):
            _conn.execute(f'CREATE TABLE IF NOT EXISTS bot_{table} (key text PRIMARY KEY, payload jsonb NOT NULL)')


def close_storage():
    with _lock:
        if _conn is not None:
            _conn.close()


class Store:
    def __init__(self, namespace, filepath):
        if namespace not in ('users', 'payments', 'trials', 'bans', 'audit'):
            raise ValueError('Unknown namespace')
        self.table = 'bot_' + namespace
        self.lock = threading.RLock()
        with _lock, _conn.transaction():
            if not _conn.execute('SELECT 1 FROM bot_imports WHERE namespace=%s', (namespace,)).fetchone():
                data = {}
                if os.path.exists(filepath):
                    with open(filepath, encoding='utf-8') as f:
                        data = json.load(f)
                    if namespace == 'payments' and isinstance(data, list):
                        data = {str(x): {'status': 'completed'} for x in data}
                    if not isinstance(data, dict):
                        raise ValueError(f'Invalid import: {namespace}')
                if _conn.execute(f'SELECT 1 FROM {self.table} LIMIT 1').fetchone():
                    raise RuntimeError(f'Unmarked nonempty table: {namespace}')
                for key, value in data.items():
                    _conn.execute(f'INSERT INTO {self.table} VALUES (%s,%s)', (key, Jsonb(value)))
                _conn.execute('INSERT INTO bot_imports(namespace) VALUES (%s)', (namespace,))
                logging.info('Imported %s: %s records (source exists: %s)', namespace, len(data), os.path.exists(filepath))
            self.records = dict(_conn.execute(f'SELECT key,payload FROM {self.table}').fetchall())

    def put(self, key, record):
        with self.lock:
            self._put(key, record)

    def _put(self, key, record):
        updated = dict(self.records)
        updated[key] = record
        self.replace(updated)

    def replace(self, updated):
        with self.lock, _lock:
            # A lost connection fails closed; systemd restart reacquires the lock.
            with _conn.transaction():
                for key in self.records.keys() - updated.keys():
                    _conn.execute(f'DELETE FROM {self.table} WHERE key=%s', (key,))
                for key, value in updated.items():
                    if key not in self.records or self.records[key] != value:
                        _conn.execute(f'INSERT INTO {self.table} VALUES (%s,%s) ON CONFLICT(key) DO UPDATE SET payload=excluded.payload', (key, Jsonb(value)))
            self.records = updated
