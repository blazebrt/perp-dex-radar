"""One remotely confirmed paper event per retained attempt. Not production activated."""
import argparse
import os
from pathlib import Path
import sqlite3
import subprocess

from v9 import paper_history as H
from v9 import prospective_paper as P
from v9 import prospective_retention as R


def retain(path, raw):
    """Exclusive write; reports are accepted only after their complete JSON can be read."""
    with Path(path).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def run(repo, event, attempt, *, remote='origin'):
    """Recover current remote history, apply one event, verify publication, retain receipt.

    Attempt directories are exclusive. Retry an uncertain attempt in a NEW directory
    with its exact event.json; never promote its unacknowledged local database.
    """
    raw = H.canonical(event)
    H.require(len(raw) <= P.MAX_EVENT, 'event exceeds limit')
    attempt = Path(attempt)
    attempt.mkdir(parents=False, exist_ok=False)
    report = dict(schema='v9.prospective-attempt/1', status='FAILED', accepted=False,
                  event_sha256=H.sha(raw), trade_authorization=False, production_qualified=False)
    stage = 'RETAIN_INPUT'
    try:
        retain(attempt/'event.json', raw)
        stage = 'RECOVER_REMOTE'
        H.require(H.git(repo, ['ls-remote', '--heads', remote, 'refs/heads/'+H.BRANCH]).strip(),
                  'existing history branch required')
        ref = 'refs/v9-prospective-runner/base'
        H.git(repo, ['fetch', '--no-tags', '--depth=1', remote, '+refs/heads/'+H.BRANCH+':'+ref])
        base = H.git(repo, ['rev-parse', ref]).decode().strip()
        report['base_commit'] = base
        ledger = attempt/'ledger.sqlite'
        if H.entries(repo, base, [R.HEAD]):
            recovered = R.restore(R.reader(repo, base), ledger)
            report['recovered_events'] = recovered['events']
            report['recovered_head'] = recovered['head']
        else:
            H.require(not H.git(repo, ['ls-tree', '-r', '--name-only', base, '--', R.PREFIX]).strip(),
                      'retained namespace has lost its head')
            H.require(isinstance(event, dict) and event.get('action') == 'authorize',
                      'remote authorization required before entry')
            report['recovered_events'] = 0
            report['recovered_head'] = '0'*64
        stage = 'APPLY_EVENT'
        P.apply(ledger, event)
        local = R.package(ledger)
        expected, _, _ = R.verify(local.__getitem__)
        stage = 'PUBLISH_EVENT'
        receipt = R.publish(repo, ledger, remote=remote)
        stage = 'VERIFY_RECEIPT'
        H.require(isinstance(receipt, dict) and receipt.get('status') in ('RETAINED_AND_VERIFIED', 'ALREADY_RETAINED'),
                  'publication not confirmed')
        retained, rows, _ = R.verify(R.reader(repo, receipt.get('commit')))
        H.require(receipt.get('head') == expected['head'] and receipt.get('events') == expected['count']
                  and retained['events'][:expected['count']] == expected['events']
                  and any(body == raw for _, body, _, _ in rows), 'receipt does not retain this event')
        report.update(status='REMOTELY_RETAINED', accepted=True, receipt=receipt,
                      remote_events=retained['count'], remote_head=retained['head'])
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, sqlite3.Error, subprocess.TimeoutExpired) as error:
        # Preserve raw input/local database. Never expose a failed event as accepted.
        report.update(status='FAILED', accepted=False, failed_stage=stage, error_type=type(error).__name__)
    retain(attempt/'report.json', H.canonical(report)+b'\n')
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True)
    parser.add_argument('--event', required=True)
    parser.add_argument('--attempt', required=True, help='New directory; retained even on failure')
    args = parser.parse_args(argv)
    with Path(args.event).open('rb') as stream:
        raw = stream.read(P.MAX_EVENT+1)
    H.require(len(raw) <= P.MAX_EVENT, 'event exceeds limit')
    report = run(args.repo, H.decode(raw), args.attempt)
    print('Prospective paper attempt: '+report['status'])
    return 0 if report['accepted'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
