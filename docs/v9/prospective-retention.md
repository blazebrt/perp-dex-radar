# Prospective ledger retention and recovery

Implemented 2026-11-29 in draft PR #30, not activated. The prospective execution
rules in prospective-paper-contract.md are unchanged. No existing quant journal,
engine, policy binding, published page or production workflow is changed.

## Storage and verification

`v9/prospective_retention.py` exports a consistent read-only SQLite snapshot after
replaying and verifying its entire event chain. Each exact canonical event body
has a SHA-256-named JSON object under `prospective-paper/events/`. A manifest binds
event order, prior digest, chained digest, count and final head. Its own immutable
copy is retained under `prospective-paper/manifests/`; `prospective-paper/head.json`
selects the current manifest. Old events and manifests are never replaced by this
writer. All source documents remain in their original event bodies.

Verification reads one caller-pinned Git commit, rejects nonregular or missing
objects and unsafe paths, checks byte limits and hashes, and replays every
prospective transition. A derived state or an unverified manifest is insufficient.
Bounds remain 10,000 events, 4 MiB per event and 64 MiB total event bodies; manifests
are limited to 4 MiB. The reader checks Git blob sizes before loading payloads.
Generic callback readers must also bound their own retrieval before allocation.

## Publication

The publisher uses only the existing `v9-market-history` branch and its separate
`prospective-paper/` namespace. It refuses to create a missing branch or reset an
existing namespace whose head has disappeared. Every commit begins at a freshly
fetched branch head, preserves other namespaces and pushes without force.

A remote ledger must be an exact prefix of the local ledger, or vice versa.
Conflicting events are rejected; they are never automatically merged, rebased or
selected by timestamp. Missing immutable objects are added, and only the head
selector advances. A concurrent unrelated writer causes a refetch/retry, at most
three attempts by default (configurable from one to five). A lost successful-push
acknowledgement is recoverable because a retry verifies that the requested events
are already retained. Post-push verification reads the fetched remote revision
and verifies the complete event chain before returning a receipt.

`ALREADY_RETAINED` means the submitted prefix is retained, not that the caller's
local ledger is the newest ledger. The receipt's commit pins the remote state;
callers must verify/restore that complete state before computing additional events.
The returned event count/head describe the submitted prefix. A stale local writer
cannot rewind the remote selector. Ambiguous network/timeout failures must not be
treated as accepted publication: retain the local files and recheck the remote.

## Recovery and runner ordering

Recovery verifies the entire pinned archive before building a temporary database,
replays the rebuilt ledger, then atomically links it to a new destination on the
same filesystem. An existing destination, including one created by a competing
recovery, is never overwritten. Temporary database files are removed on completion
or ordinary failure. An interrupted process may leave a temporary file; it is not
an accepted ledger. Recovery requires a filesystem supporting atomic hard links.

The production caller must implement this order before activation:

1. Resolve and pin the retained branch revision; verify/recover its complete ledger.
2. Record a candidate authorization locally and publish it successfully before
   proceeding to a later quote/entry. A local SQLite success alone is insufficient.
3. Record a subsequent entry or observation and verify its remote receipt before
   exposing it as retained. Preserve failed local publication material for review.
4. On runner loss or an uncertain acknowledgement, restore the retained state and
   retry the same event only if it is absent. Identical accepted events are no-ops.

No production caller or workflow is activated by this change. Local unacknowledged
events may be lost with the runner; this transport cannot recover bytes that were
never published. It provides no order execution or guarantee of an external fill.

## Python interface

```python
from v9 import prospective_retention as retention

files = retention.package("ledger.sqlite")
retention.verify(files.__getitem__)
# Production publication requires separately authorized integration:
# receipt = retention.publish(existing_checkout, "ledger.sqlite")
# read = retention.reader(existing_checkout, receipt["commit"])
# retention.restore(read, "new-recovered-ledger.sqlite")
```

Tests use temporary local bare Git repositories only. They cover exact recovery,
retry after simulated runner loss, original-tier retention, stale-prefix refusal
to rewind, divergent histories, corrupt/missing/oversized objects, missing branches,
orphaned namespaces, lost push acknowledgements, preservation of a concurrent
paper-history writer, and a destination race during recovery.

## Qualification still required

This completes the transport/recovery implementation, not hosted qualification.
Git content consistency is not authentication of upstream quotes or capture times.
A separately retained commit/head receipt is needed to detect rollback relative
to an earlier observation. A deliberately selected older commit is a historical
snapshot, not a claim that no newer events exist. Repository access controls,
long-term storage growth (including historical manifests), provider availability,
hosted interruption recovery and production runtime bounds remain unqualified.

F4 still needs verified source/clock/instrument adapters, a production caller with
the ordering above, prospective-book risk/cost treatment, separate page integration
and an authorized qualification Scan. Historical unknowns and unqualified net
returns remain unknown. No new strategy or research outcome is promoted.
