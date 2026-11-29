"""End-to-end caller integration against temporary local Git remotes only."""
import sqlite3
import unittest
from unittest.mock import patch

from tests import test_v9_paper_history as F
from tests.test_v9_prospective_paper import auth, event, sources, quote
from v9 import paper_history as H
from v9 import prospective_paper as P
from v9 import prospective_retention as R
from v9 import prospective_runner as C


class Caller(unittest.TestCase):
    setUp = F.LocalPublication.setUp
    head = F.LocalPublication.head

    def authorize(self):
        result = C.run(self.repo, auth(), self.root/'authorization')
        self.assertTrue(result['accepted'])
        state = P.inspect(self.root/'authorization'/'ledger.sqlite')
        return next(iter(state['entries']))

    def test_remote_authorization_then_entry_and_exact_retry_after_runner_loss(self):
        key = self.authorize()
        e = event('enter', key, 110, sources=sources(), quote=quote(109))
        entered = C.run(self.repo, e, self.root/'entry')
        self.assertTrue(entered['accepted'])
        self.assertEqual(entered['recovered_events'], 1)
        self.assertEqual(entered['remote_events'], 2)
        retained = self.head()
        retried = C.run(self.repo, e, self.root/'retry')
        self.assertTrue(retried['accepted'])
        self.assertEqual(retried['remote_events'], 2)
        self.assertEqual(self.head(), retained)
        self.assertFalse(retried['production_qualified'])
        self.assertEqual(H.decode((self.root/'retry'/'report.json').read_bytes()), retried)

    def test_failed_authorization_publication_cannot_be_used_for_entry(self):
        with patch.object(R, 'publish', side_effect=RuntimeError('synthetic network failure')):
            failed = C.run(self.repo, auth(), self.root/'failed')
        self.assertFalse(failed['accepted'])
        self.assertEqual(failed['failed_stage'], 'PUBLISH_EVENT')
        local = P.inspect(self.root/'failed'/'ledger.sqlite')
        key = next(iter(local['entries']))
        entered = C.run(self.repo, event('enter', key, 110, sources=sources(), quote=quote(109)), self.root/'blocked')
        self.assertFalse(entered['accepted'])
        self.assertEqual(entered['failed_stage'], 'RECOVER_REMOTE')
        self.assertFalse((self.root/'blocked'/'ledger.sqlite').exists())
        self.assertTrue((self.root/'failed'/'event.json').exists())

    def test_lost_acknowledgement_at_caller_boundary_recovers_exact_event(self):
        real = R.publish
        def lost(*args, **kwargs):
            real(*args, **kwargs)
            raise RuntimeError('synthetic reply loss')
        with patch.object(R, 'publish', side_effect=lost):
            result = C.run(self.repo, auth(), self.root/'lost')
        self.assertFalse(result['accepted'])
        retained = self.head()
        retry = C.run(self.repo, H.decode((self.root/'lost'/'event.json').read_bytes()), self.root/'recovered')
        self.assertTrue(retry['accepted'])
        self.assertEqual(retry['remote_events'], 1)
        self.assertEqual(self.head(), retained)

    def test_unverified_receipt_and_sqlite_failure_are_never_accepted(self):
        base = self.head()
        with patch.object(R, 'publish', return_value=dict(status='RETAINED_AND_VERIFIED', commit=base)):
            failed = C.run(self.repo, auth(), self.root/'false-receipt')
        self.assertFalse(failed['accepted'])
        self.assertEqual(failed['failed_stage'], 'VERIFY_RECEIPT')
        with patch.object(P, 'apply', side_effect=sqlite3.OperationalError('synthetic disk failure')):
            failed = C.run(self.repo, auth(), self.root/'disk-failed')
        self.assertFalse(failed['accepted'])
        self.assertEqual(failed['failed_stage'], 'APPLY_EVENT')

    def test_attempt_is_exclusive_and_fresh_remote_state_prevents_stale_entry(self):
        key = self.authorize()
        with self.assertRaises(FileExistsError): C.run(self.repo, auth(), self.root/'authorization')
        cancelled = C.run(self.repo, event('cancel', key, 105, reason='DEMOTED'), self.root/'cancel')
        self.assertTrue(cancelled['accepted'])
        e = event('enter', key, 110, sources=sources(), quote=quote(109))
        failed = C.run(self.repo, e, self.root/'stale-entry')
        self.assertFalse(failed['accepted'])
        self.assertEqual(failed['recovered_events'], 2)
        self.assertEqual(failed['failed_stage'], 'APPLY_EVENT')
        self.assertEqual(R.verify(R.reader(self.repo, self.head()))[0]['count'], 2)

    def test_report_write_failure_returns_no_acceptance_and_retry_is_safe(self):
        real = C.retain
        def fail_report(path, raw):
            if path.name == 'report.json':
                raise OSError('synthetic report write failure')
            return real(path, raw)
        with patch.object(C, 'retain', side_effect=fail_report):
            with self.assertRaises(OSError): C.run(self.repo, auth(), self.root/'no-report')
        self.assertFalse((self.root/'no-report'/'report.json').exists())
        retained = self.head()
        recovered = C.run(self.repo, auth(), self.root/'retry-report')
        self.assertTrue(recovered['accepted'])
        self.assertEqual(self.head(), retained)


if __name__ == '__main__':
    unittest.main()
