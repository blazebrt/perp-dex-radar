"""Temporary local Git remotes only; never publish to GitHub or fetch market data."""
from pathlib import Path
import unittest
from unittest.mock import patch

from tests import test_v9_paper_history as F
from tests.test_v9_prospective_paper import auth, event, sources, quote
from v9 import paper_history as H
from v9 import prospective_paper as P
from v9 import prospective_retention as R


class Retention(unittest.TestCase):
    setUp = F.LocalPublication.setUp
    head = F.LocalPublication.head

    def ledger(self, name='ledger.sqlite'):
        path = self.root/name
        key = P.apply(path, auth())['key']
        return path, key

    def test_roundtrip_exact_events_original_tier_and_retry_after_runner_loss(self):
        ledger, key = self.ledger()
        R.publish(self.repo, ledger)
        entry = event('enter', key, 110, sources=sources(), quote=quote(109))
        P.apply(ledger, entry)
        result = R.publish(self.repo, ledger)
        self.assertEqual(result['status'], 'RETAINED_AND_VERIFIED')
        pinned = self.head()
        recovered = self.root/'recovered.sqlite'
        R.restore(R.reader(self.repo, pinned), recovered)
        self.assertEqual(P.inspect(ledger), P.inspect(recovered))
        self.assertEqual(P.apply(recovered, entry)['status'], 'ALREADY_RETAINED')
        self.assertEqual(R.publish(self.repo, recovered)['status'], 'ALREADY_RETAINED')
        self.assertEqual(pinned, self.head())
        self.assertEqual(self.cmd('--git-dir', str(self.remote), 'show', pinned+':README'), b'existing market history\n')
        before = recovered.read_bytes()
        with self.assertRaises(ValueError): R.restore(R.reader(self.repo, pinned), recovered)
        self.assertEqual(before, recovered.read_bytes())

    def test_stale_prefix_does_not_rewind_and_divergent_writer_is_rejected(self):
        ledger, key = self.ledger()
        files = R.package(ledger)
        other = self.root/'other.sqlite'
        R.restore(files.__getitem__, other)
        P.apply(ledger, event('cancel', key, 101, reason='MISSING_PRICE'))
        R.publish(self.repo, ledger)
        pinned = self.head()
        self.assertEqual(R.publish(self.repo, other)['status'], 'ALREADY_RETAINED')
        self.assertEqual(self.head(), pinned)
        P.apply(other, event('cancel', key, 102, reason='OPERATOR_CANCELLED'))
        with self.assertRaisesRegex(ValueError, 'divergent'): R.publish(self.repo, other)
        self.assertEqual(self.head(), pinned)

    def test_corruption_missing_prefix_oversized_and_unsafe_objects_refused(self):
        ledger, _ = self.ledger()
        files = R.package(ledger)
        manifest = H.decode(files[R.HEAD]); path = manifest['events'][0]['path']
        for raw in (b'{}', b'x'*(P.MAX_EVENT+1)):
            broken = dict(files); broken[path] = raw
            with self.assertRaises(ValueError): R.verify(broken.__getitem__)
        broken = dict(files); del broken[path]
        with self.assertRaises(KeyError): R.restore(broken.__getitem__, self.root/'absent.sqlite')
        self.assertFalse((self.root/'absent.sqlite').exists())
        with patch.object(R, 'MAX_TOTAL', 1):
            with self.assertRaises(ValueError): R.verify(files.__getitem__)
        R.publish(self.repo, ledger)
        with self.assertRaises(ValueError): R.reader(self.repo, self.head())('../README')
        with self.assertRaises(ValueError): R.reader(self.repo, 'main')

    def test_lost_push_acknowledgement_recovers_without_new_commit(self):
        ledger, _ = self.ledger()
        original = H.git
        pushed = []
        def git(repo, args, **kwargs):
            out = original(repo, args, **kwargs)
            if args[0] == 'push' and not pushed:
                pushed.append(self.head())
                raise RuntimeError('synthetic lost acknowledgement')
            return out
        with patch.object(H, 'git', side_effect=git):
            result = R.publish(self.repo, ledger)
        self.assertEqual(result['status'], 'ALREADY_RETAINED')
        self.assertEqual(self.head(), pushed[0])

    def test_unrelated_concurrent_writer_is_preserved_on_retry(self):
        ledger, _ = self.ledger()
        original = H.git
        raced = []
        def git(repo, args, **kwargs):
            if args[0] == 'push' and not raced:
                raced.append(True)
                # An independent existing history publisher advances the same branch.
                files, snapshot = H.package(self.site)
                with patch.object(H, 'git', original):
                    H.publish(self.repo, files, snapshot)
                raced.append(snapshot)
            return original(repo, args, **kwargs)
        with patch.object(H, 'git', side_effect=git):
            result = R.publish(self.repo, ledger)
        self.assertEqual(result['status'], 'RETAINED_AND_VERIFIED')
        self.assertIn(raced[1], H.entries(self.repo, self.head(), [raced[1]]))
        self.assertEqual(R.verify(R.reader(self.repo, self.head()))[0]['count'], 1)

    def test_missing_branch_and_orphaned_namespace_are_never_reset(self):
        ledger, _ = self.ledger()
        with patch.object(H, 'BRANCH', 'missing-branch'):
            with self.assertRaisesRegex(ValueError, 'existing'): R.publish(self.repo, ledger)
        # Seed an incomplete retained namespace on the local synthetic history branch.
        self.cmd('checkout', '-B', 'history-test', 'HEAD', cwd=self.repo)
        orphan = self.repo/R.PREFIX/'orphan'; orphan.parent.mkdir(); orphan.write_bytes(b'preserve')
        self.cmd('add', R.PREFIX, cwd=self.repo); self.cmd('commit', '-m', 'synthetic orphan', cwd=self.repo)
        self.cmd('push', 'origin', 'HEAD:refs/heads/'+H.BRANCH, cwd=self.repo)
        before = self.head()
        with self.assertRaisesRegex(ValueError, 'lost its head'): R.publish(self.repo, ledger)
        self.assertEqual(self.head(), before)

    def test_restore_destination_race_never_overwrites_the_winner(self):
        ledger, _ = self.ledger()
        files = R.package(ledger)
        destination = self.root/'winner.sqlite'
        original = R.os.link
        def link(source, target):
            Path(target).write_bytes(b'another recovery won')
            return original(source, target)
        with patch.object(R.os, 'link', side_effect=link):
            with self.assertRaises(FileExistsError): R.restore(files.__getitem__, destination)
        self.assertEqual(destination.read_bytes(), b'another recovery won')
        self.assertEqual(list(self.root.glob('prospective-recovery-*')), [])


if __name__ == '__main__':
    unittest.main()
