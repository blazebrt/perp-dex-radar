# Remotely confirmed prospective paper caller

Implemented in draft PR #30 on 2026-11-29. No production workflow is activated.
`v9/prospective_runner.py` joins the existing prospective lifecycle and retention
modules without changing their execution rules or the frozen quant engine.

## One event, one retained attempt

The caller creates an exclusive attempt directory and retains the canonical event
input before accessing the remote. It fetches the existing history branch and
pins its current revision. If a prospective ledger exists, the entire verified
ledger is recovered into a new SQLite file. If none exists, only an authorization
event may initialize it; an orphaned namespace or missing branch is refused.

An entry therefore cannot use an authorization that exists only in an earlier
attempt's local database. Every invocation starts from remote retained state.
Later remote cancellations and entries are observed before a new transition is
attempted. The caller applies exactly one event, publishes the resulting prefix,
then independently verifies the receipt's pinned revision. Acceptance requires:

- a recognized successful publication status;
- the receipt count/head matching the local verified prefix;
- that prefix appearing unchanged in the retained remote history;
- the exact canonical event body appearing in the verified retained rows.

Only after those checks does the caller write a `REMOTELY_RETAINED` report with
`accepted: true`. This means acceptance into the retained paper ledger, never
permission to trade or a qualified outcome. `trade_authorization` and
`production_qualified` remain false. No state is published to product pages.

## Failure and recovery

Ordinary acquisition, validation, SQLite and publication failures return a FAILED
report with accepted=false, the failed stage and error class. Error payloads and
remote command output are not copied into reports. Exact inputs and any local
database remain in the attempt directory. A failed publication can have succeeded
remotely before its acknowledgement was lost; failure is not proof of absence.

Retry in a NEW attempt directory using the previous attempt's exact event.json.
The caller first recovers the current remote state. An already retained identical
event is a no-op, including when the remote ledger has advanced afterward. A
conflicting or now-invalid event fails rather than being silently rewritten.
Never copy an unacknowledged local ledger over the remote or overwrite an attempt.

If writing the final report fails, the call raises and returns no acceptance. A
fresh retry still recovers a remotely retained event without duplicating it.
Process cancellation, host loss or a filesystem failure can prevent any report;
absence of a complete report is not acceptance. Completed reports can be checked
against their pinned remote receipt. Exclusive input/report writes are flushed
and synced; they are not a substitute for separately retained attempt diagnostics.

## Interface

```text
python -m v9.prospective_runner --repo <existing-checkout> --event <event.json> --attempt <new-directory>
```

Exit code 0 means a verified receipt was retained locally; ordinary reported
failures return 1. Invalid command input, an existing attempt directory or a
failure to retain the final report can raise and also must be treated as failure.
The event schema and fixed paper execution rules are in prospective-paper-contract.md.
The remote branch, immutable objects, prefix conflict rules and bounds are in
prospective-retention.md. Publication uses the already configured remote and
existing branch; this command must not be enabled in production without review.

## Validation and remaining qualification

Tests use temporary local bare Git repositories. They exercise remote
authorization before entry, exact retry after simulated runner loss, rejection
of a local-only authorization, lost caller-level acknowledgements, false receipts,
SQLite failure, exclusive attempts, stale-entry rejection after remote cancellation,
and final-report write failure followed by safe recovery.

The caller consumes supplied source documents and quotes. It does not authenticate
their timestamps or obtain quotes itself. Production quote acquisition must occur
after confirmed authorization, with independently verified clock/instrument/source
bindings; self-declared event times cannot establish that order by themselves.
Hosted permissions, interruption recovery, diagnostic retention, resource bounds
and workflow integration still require qualification. Prospective-book sizing,
cost/funding treatment and separate page integration also remain open. No market
data is collected, no new study is run, and no existing journal entry acquires a tier.
