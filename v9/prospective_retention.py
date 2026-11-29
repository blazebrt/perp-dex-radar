"""Append-only prospective event transport and exclusive, verified local recovery."""
from contextlib import closing
import os
from pathlib import Path
import re
import sqlite3
import tempfile

from v9 import paper_history as H
from v9 import prospective_paper as P

PREFIX = 'prospective-paper/'
HEAD = PREFIX+'head.json'
MAX_MANIFEST = 4 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024


def package(ledger):
    with closing(sqlite3.connect(Path(ledger).resolve().as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        _, head, count = P.replay(db)
        refs, files = [], {}
        for seq, body, previous, digest in db.execute('SELECT seq, body, previous, digest FROM events ORDER BY seq'):
            path = PREFIX+'events/'+H.sha(body)+'.json'
            files[path] = body
            refs.append(dict(seq=seq, path=path, previous=previous, digest=digest))
    manifest = H.canonical(dict(schema='v9.prospective-retention/1', contract=P.CONTRACT,
                                head=head, count=count, events=refs))
    H.require(len(manifest) <= MAX_MANIFEST, 'manifest exceeds limit')
    path = PREFIX+'manifests/'+H.sha(manifest)+'.json'
    files[path] = manifest
    files[HEAD] = manifest
    return files


def verify(read):
    """Verify one caller-pinned tree and replay every event without database writes."""
    body = read(HEAD)
    H.require(isinstance(body, bytes) and len(body) <= MAX_MANIFEST, 'manifest exceeds limit')
    manifest = H.decode(body)
    H.require(isinstance(manifest, dict) and manifest.get('schema') == 'v9.prospective-retention/1'
              and manifest.get('contract') == P.CONTRACT, 'invalid retention contract')
    refs = manifest.get('events')
    H.require(isinstance(refs, list) and len(refs) <= P.MAX_EVENTS
              and type(manifest.get('count')) is int and manifest['count'] == len(refs), 'invalid event inventory')
    retained = PREFIX+'manifests/'+H.sha(body)+'.json'
    H.require(read(retained) == body, 'immutable manifest missing or changed')
    state, previous, total, rows, seen = dict(last_at=0, entries={}), '0'*64, 0, [], set()
    for seq, ref in enumerate(refs, 1):
        H.require(isinstance(ref, dict) and type(ref.get('seq')) is int and ref['seq'] == seq
                  and isinstance(ref.get('path'), str)
                  and re.fullmatch(PREFIX+r'events/[a-f0-9]{64}\.json', ref['path']), 'invalid event reference')
        raw = read(ref['path'])
        H.require(isinstance(raw, bytes) and len(raw) <= P.MAX_EVENT, 'event exceeds limit')
        total += len(raw)
        H.require(total <= MAX_TOTAL and ref['path'] not in seen, 'duplicate or oversized event history')
        seen.add(ref['path'])
        H.require(H.sha(raw) == ref['path'].rsplit('/', 1)[1][:-5]
                  and ref.get('previous') == previous
                  and ref.get('digest') == H.sha(previous.encode()+raw), 'event chain mismatch')
        event = H.decode(raw)
        H.require(H.canonical(event) == raw, 'noncanonical event')
        P.transition(state, event)
        previous = ref['digest']
        rows.append((seq, raw, ref['previous'], previous))
    H.require(manifest.get('head') == previous, 'ledger head mismatch')
    return manifest, rows, state


def restore(read, destination):
    """Create a new SQLite file only after a full pinned archive verification."""
    manifest, rows, _ = verify(read)
    destination = Path(destination)
    H.require(not destination.exists(), 'restore destination exists')
    fd, name = tempfile.mkstemp(prefix='prospective-recovery-', suffix='.sqlite', dir=destination.parent)
    os.close(fd)
    try:
        with closing(sqlite3.connect(name)) as db, db:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('CREATE TABLE events (seq INTEGER PRIMARY KEY, body BLOB NOT NULL UNIQUE, previous TEXT NOT NULL, digest TEXT NOT NULL UNIQUE)')
            db.executemany('INSERT INTO events VALUES (?, ?, ?, ?)', rows)
            _, head, count = P.replay(db)
            H.require(head == manifest['head'] and count == manifest['count'], 'restored ledger mismatch')
        # Atomic no-clobber publication on the same filesystem, including a destination race.
        os.link(name, destination)
    finally:
        Path(name).unlink(missing_ok=True)
    return dict(status='RESTORED_AND_VERIFIED', events=manifest['count'], head=manifest['head'],
                trade_authorization=False)


def reader(repo, revision):
    H.require(isinstance(revision, str) and re.fullmatch('[a-f0-9]{40}', revision), 'pin a commit SHA')
    H.require(H.git(repo, ['rev-parse', revision+'^{commit}']).decode().strip() == revision, 'not a commit')

    def read(path):
        H.require(path == HEAD or re.fullmatch(PREFIX+r'(?:events|manifests)/[a-f0-9]{64}\.json', path),
                  'invalid retention path')
        refs = H.entries(repo, revision, [path])
        H.require(path in refs, 'missing retained object')
        size = int(H.git(repo, ['cat-file', '-s', refs[path]]))
        H.require(size <= max(MAX_MANIFEST, P.MAX_EVENT), 'retained object exceeds limit')
        return H.git(repo, ['cat-file', 'blob', refs[path]])
    return read


def publish(repo, ledger, *, remote='origin', attempts=3):
    """Publish a prefix extension to the existing history branch; never force or merge forks."""
    H.require(type(attempts) is int and 1 <= attempts <= 5, 'invalid attempt limit')
    files = package(ledger)
    local, _, _ = verify(files.__getitem__)
    H.require(H.git(repo, ['ls-remote', '--heads', remote, 'refs/heads/'+H.BRANCH]).strip(),
              'existing history branch required')
    ref = 'refs/v9-prospective-retention/base'
    for attempt in range(attempts):
        H.git(repo, ['fetch', '--no-tags', '--depth=1', remote, '+refs/heads/'+H.BRANCH+':'+ref])
        base = H.git(repo, ['rev-parse', ref]).decode().strip()
        read = reader(repo, base)
        current = H.entries(repo, base, [HEAD])
        if current:
            other, _, _ = verify(read)
            common = min(other['count'], local['count'])
            H.require(other['events'][:common] == local['events'][:common], 'divergent ledger history')
            if other['count'] >= local['count']:
                return dict(status='ALREADY_RETAINED', commit=base, events=local['count'], head=local['head'],
                            trade_authorization=False)
        else:
            H.require(not H.git(repo, ['ls-tree', '-r', '--name-only', base, '--', PREFIX]).strip(),
                      'retained namespace has lost its head')
        existing = H.entries(repo, base, list(files))
        for path in existing:
            if path != HEAD:
                H.require(read(path) == files[path], 'immutable retention conflict')
        with tempfile.TemporaryDirectory(prefix='prospective-index-') as tmp:
            env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp)/'index'),
                       GIT_AUTHOR_NAME='perp-dex-radar', GIT_AUTHOR_EMAIL='actions@users.noreply.github.com',
                       GIT_COMMITTER_NAME='perp-dex-radar', GIT_COMMITTER_EMAIL='actions@users.noreply.github.com')
            H.git(repo, ['read-tree', base], env=env)
            for path, raw in files.items():
                if path in existing and path != HEAD:
                    continue
                oid = H.git(repo, ['hash-object', '-w', '--stdin'], data=raw).decode().strip()
                H.git(repo, ['update-index', '--add', '--cacheinfo', '100644,'+oid+','+path], env=env)
            tree = H.git(repo, ['write-tree'], env=env).decode().strip()
            commit = H.git(repo, ['commit-tree', tree, '-p', base, '-m', 'Retain prospective paper events'], env=env).decode().strip()
        try:
            H.git(repo, ['push', '--no-verify', remote, commit+':refs/heads/'+H.BRANCH])
        except RuntimeError:
            if attempt+1 == attempts:
                raise
            continue
        H.git(repo, ['fetch', '--no-tags', '--depth=1', remote, '+refs/heads/'+H.BRANCH+':'+ref])
        pinned = H.git(repo, ['rev-parse', ref]).decode().strip()
        retained, _, _ = verify(reader(repo, pinned))
        H.require(retained['events'][:local['count']] == local['events'], 'remote verification failed')
        return dict(status='RETAINED_AND_VERIFIED', commit=pinned, events=local['count'], head=local['head'],
                    trade_authorization=False)
    raise RuntimeError('retention attempts exhausted')
