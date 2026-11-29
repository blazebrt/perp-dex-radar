# Source health monitoring and audit loading

## G1: all active v9 market sources

`v9/source_health.py` reads the collector's document without modifying it. The Scan workflow runs it in a separate `always()` step after collection, including when collection fails, and passes the collector step outcome. An old but still recent file cannot conceal a failed collector. The monitor emits GitHub Actions warning annotations, an all-source job summary and a JSON report retained for 14 days. Its nonzero status on alerts does not prevent the rest of Scan from publishing. No external messages are sent.

The registry covers all 16 currently active market-context sources. Missing or unregistered sources, unavailable responses, invalid/future fetch timestamps, fetch age over two hours, document expiration and malformed/ambiguous JSON alert. An absent optional CoinGecko key is explicitly NOT_CONFIGURED, not a healthy response. Gate coverage checks requested versus answered counts, retained asset coverage and every retained asset's observation time; one successful answer cannot hide a partial batch.

Fresh downloads do not establish fresh observations. Retained upstream timestamps are checked separately for Deribit DVOL (two hours), Fear & Greed/stablecoin supply (two days), CoinGecko global and Bitfinex margin (two hours), Gate assets (two hours), and ETF observations (seven calendar days, allowing weekends/holidays). Future timestamps beyond five minutes alert. These are operational budgets, not trading or research thresholds. Sources lacking independently retained upstream timestamps are labelled FETCH_ONLY; the monitor does not claim their market observations are fresh or correct. The job summary states this limitation.

Raw exception messages and API payloads are not copied into alerts. Source names are escaped for workflow annotations and summaries. Tests cover every source's error/omission, stale and future observations despite fresh fetches, age boundaries, partial coverage, missing/malformed files, duplicate JSON keys, collector failure behind a recent file, optional keys, and hostile source labels. The existing market document, trading decisions and pages are unchanged; no parity golden was regenerated.

Implementation and workflow wiring are complete in draft PR #30. Production activation awaits merge authorization and a post-merge Scan check. This is monitoring of the active v9 market layer, not every surveyed but unused service, an independent price-quality audit, or an external watchdog for a workflow that never starts.

## G2: verified existing compressed, page-specific loading

No new page behavior is claimed here. The existing snapshot producer writes compact JSON and deterministic gzip. Its existing regression verifies byte reproducibility and decompressed equality. `DESK.loadAudit()` requests gzip when decompression is supported and falls back to JSON if unavailable/corrupt or unsupported. New runtime tests exercise these paths with actual compressed bytes.

The Today page requests decision and market context only; it never loads the audit. Portfolio renders the decision summary before awaiting audit detail. New page-script runtime checks use a deliberately unresolved audit request to prove that order. The full audit remains available for inspection; no records are discarded to reduce size. G2's existing implementation is now explicitly verified and recorded complete.

## Remaining delivery plan

There are 10 open core acceptance items. C4 and D1b are explicitly skipped optional scope under the owner's direction (2026-11-24); they are not passed studies or remaining owner-input requests. This is a count of major acceptance items, not estimated days or remaining coding tasks.

| Items | What actually remains |
|---|---|
| A4, A5, D3 | Complete-return evidence is unavailable under the frozen hourly definitions/coverage. No zero substitution, retroactive definition edits or invented funding can close them. |
| A6 | Feasibility review complete: current single-job design is NO_GO. Exact 465-unit source-shard metadata plan retained. Synthetic partition workers, independent transport verification and global reconstruction now pass parity/audit checks. Local synthetic persistent claims and recovery are now implemented (`a6-partition-coordination.md`). Shared synthetic claims/result retention and separate-checkout recovery are implemented in a local-bare-Git reference transport (`a6-partition-transport.md`). Storage now separates metadata from byte-exact object chunks; full-payload Git is rejected for production (`a6-storage-decision.md`). Global input restoration is now one unit at a time during merging/publication/recovery (`a6-streaming-merge.md`). Object publication now avoids a second result tree and verifies stored chunks directly on retry (`a6-direct-publication.md`). Remaining: complete original-output/summary/source/audit/object-storage resource bounds, permanent hosted retention/coordination, production bindings and independent qualification before controlled activation. No additional interchangeable local backend. See `a6-partition-execution.md`. See `phase-a6-feasibility-decision.md`; no more default small benchmarks. |
| A7, D4, D6 | A7 full captured-population collection and assessment are finished: 470 requests, 462 validated responses, eight failures; dataset NOT ACCEPTED (`venue-history-acquisition.md`); the 5,000-candle rolling limit and historical-universe uncertainty remain explicit. Source/coverage review, immutable preregistration, implementation and independently verified studies. Archive first observation must not be presented as verified listing inception. D4 has an offline source-bound premium-index importer and three verified real ZIP/checksum samples (18 bars); the directory chain reaches its terminal page with 1,011 observed prefixes and five explicitly unsupported symbols. The traversal is not atomic and historical coverage remains unverified. See `premium-source-assessment.md`. D6 source-contract review and an offline content-bound observation checker are implemented; verified event/identity coverage and the preregistered study remain. |
| D5, E3 | All five causal regime definitions and bounded offline diagnostic reporting are implemented together (`regime-research-contract.md`). Prospective capture/fetch timing and a three-feature history adapter are implemented; old compact history cannot supply BTC closes/completed DVOL candles; separate bounded raw capture now supplies those prospective paths, with one exact live capture retained. Accepted source/publication histories, full study preregistration, independently verified untouched evidence and a bound policy release remain required. Diagnostic reports cannot authorize live gating. |
| F4 | The retained-ledger page is implemented; durable observation capture is implemented but inactive; archive browsing and exact original-source retention/offline re-verification are implemented; a pinned cross-capture inventory/consistency checker is implemented; entry-time attribution and production qualification remain. F3 current-source context is complete. See `product-context-ledger.md`. |
| C4, D1b (optional; SKIPPED) | No optional credentials or prospective XS_FLOW_MOM collection will block delivery. Neither is claimed completed or scientifically qualified. |

F3 and the retained F4 page are now implemented. F4 closure needs prospective entry attribution/full-history retention; do not infer it from current policy. Do not resume serial small A6 benchmarks as the default next task. An A6 continuation must have a concrete feasibility decision or implementation target. Missing scientific evidence remains visible separately from completed software. No merge, deployment, new strategy promotion or market study was performed in this change.

E1 ranking and E2 tier/covariance sizing plus whole-book reduction-only targets are implemented in the draft. E2 includes modeled turnover costs, post-cost caps and Phase 10 verification, with a read-only Portfolio display. Activation awaits merge review; no execution-ready order list is claimed. See `whole-book-balancing.md`.

B9 follow-ups are now dispositioned in `b9-followup-dispositions.md`. The draft Emerging-authority correction removes unsupported signal evidence without changing directional decisions or research authority.

## Owner dependency direction (2026-11-18)

Do not ask the owner to supply external accounts, buckets, credentials or budgets. Use available tools and existing services; explicitly skip unavailable optional dependencies. Do not convert a missing required acceptance check into a pass. The earlier A6 storage-account request is withdrawn. `a6-github-recovery.md` provides a small existing-GitHub cross-job recovery alternative; it does not claim permanent storage or full-volume readiness. If that route cannot meet production requirements, record the limitation and advance another actionable roadmap item rather than waiting for the owner.

Hosted alternative result: GitHub run 44368737167 passed the 26,513-byte synthetic cross-runner handoff and exact recovery/refusal checks. Evidence is committed in `research/v9/a6_github_recovery.json`. This limited hosted check is complete without an owner-provided account; permanent/full-volume storage and resource gates remain open. Do not re-request a bucket or budget.


## 2026-11-27: separate prospective ledger implementation

The owner selected a separate ledger rather than modifying frozen quant behavior. The offline lifecycle in v9/prospective_paper.py now retains a candidate-specific audited decision before a later quote, rechecks entry authority, preserves the original tier, and records cancellation and observed stop/time exits in an atomic local event journal. See prospective-paper-contract.md for fixed rules and limits. No live workflow uses it yet, and costs/funding/net R remain unknown.

F4 next work is production integration and qualification: authenticated source timing and instrument mapping, durable remote retention/recovery, prospective-book risk/cost treatment, separate page integration with pinned deltas, then an authorized qualification Scan. Do not return to retrospective tier inference or modify the old quant journal. The offline lifecycle is implemented; F4 acceptance and the ten-item core count remain unchanged until those requirements are met.


## 2026-11-29: prospective retention implementation

Transport and recovery are now implemented in v9/prospective_retention.py; see prospective-retention.md. Verified event prefixes extend the existing history branch without force, unrelated writers are preserved, conflicting histories stop, and recovery creates only a new database. Temporary local Git tests cover retries and recovery. Production is not activated: the caller must restore the latest retained state, remotely retain authorization before entry and confirm retention before presenting records. Hosted interruption/resource qualification, source timing/identity, book risk/cost treatment and page integration still precede F4 completion. The ten-core-item count is unchanged.


## 2026-11-29: remote-confirming caller implementation

v9/prospective_runner.py now joins current remote recovery, one-event application and verified publication in an exclusive retained attempt. It refuses entry from local-only authorization and emits acceptance only after the exact event and local prefix are verified at the remote receipt commit. Safe retries, failed-report recovery and stale remote state are tested with local remotes; see prospective-runner.md. No workflow is activated. Next integration work is a source/clock/instrument adapter that obtains quotes after confirmed authorization, followed by hosted caller qualification, diagnostic retention, book risk/cost treatment and separate page integration. The ten-core-item count remains unchanged.
