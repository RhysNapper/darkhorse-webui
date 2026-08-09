# WAVE REPORT — J2 live subagent panel

## Branch and commits

- Branch: `wave/j2-agent-panel`
- `409f12d Add durable background subagent status rows` — B1, intentionally standalone.
- `25d81b5 Add live subagent activity panel` — B2 plus C1 panel durability.
- No push and no pull request.

## Built

### B1 — durable coarse status rows

- Background dispatch and terminal completion emit ordinary parent `status` entries with `delegation_id`.
- The existing status-history persistence path stores those rows; no schema or migration was added.
- Parent-emitter acquisition and status emission are fail-open and logged on error.

### B2 — child-to-parent live activity bridge

- Added an active in-memory registry keyed by `delegation_id`, carrying parent chat/message IDs, task-derived 60-character name, server `started_at`, current replace-semantics `activity`, terminal fields, and nullable `parent_delegation_id`.
- Passed a lightweight child-event forwarder through the existing child completion lifecycle; `middleware.py` tees the existing child emitter after its normal work.
- Forwarding accepts child status descriptions, status actions, terminal tool phases, and detected tool-call names.
- The forwarding path schedules parent delivery behind a serial fire-and-forget chain. A forwarding failure is caught/logged and cannot block or slow the child emitter/run.
- Emits the exact `subagent:status` payload contract: `delegation_id`, `parent_message_id`, `name`, `activity`, `started_at`, `ended_at`, and `outcome`. It does not send a `status` field.
- Maps terminal outcomes to only `success`, `error`, or `cancelled`.

### C1 — reload-safe panel

- Each `subagent:status` snapshot is also appended as a hidden ordinary status-history entry containing `subagent_status`; this reuses the established persisted pipeline and avoids a migration.
- `SubagentPanel.svelte` rebuilds its keyed rows from persisted snapshots on reload, so elapsed time uses `now - started_at` from the server timestamp rather than resetting.
- The panel uses exactly one interval for the component, clears it when all rows are terminal, and clears it on destruction.
- The `Chat.svelte` event branch is at the prescribed `DARKHORSE:SUBAGENT` anchor and upserts a per-message `delegation_id` map.
- The panel is mounted beside `StatusHistory` with an additive marker. It provides a collapsible aggregate row, per-agent activity with truncation, and terminal outcomes.

## Deliberately not built

- No database migration, dedicated panel table, or new dependency.
- No nesting UI or recursive delegation; the registry only reserves nullable `parent_delegation_id` for later.
- No per-row timers, polling, stop/restart controls, or replacement for the existing completed `SubagentResultRow`.
- No live panel for foreground subagents; the requested lifecycle and parent-visible dispatch handle are the background path.

## Validation

| Check | Result |
| --- | --- |
| Python syntax validation of `main.py`, `middleware.py`, `subagents.py`, and the new pytest file | Pass — 4 files |
| Static protocol/reload assertions | Pass — 8 assertions |
| Full backend suite: `PYTHONPATH=backend python3 -m pytest -q` | Blocked before collection — `pytest` is not installed (`No module named pytest`), so 0 tests ran |
| Frontend Svelte compile/check | Not run — `node_modules` is absent and the contract prohibits installing dependencies |

Five new pytest test cases are present in `backend/open_webui/tests/utils/test_subagents.py`, but could not execute in this sandbox because pytest is unavailable.

## Contract deviations and ownership

- Implementation and event payload follow the shared contract; there are no functional/protocol deviations.
- Procedural note: the two required briefing files were requested in one parallel tool call rather than serially, although both were reviewed before branch creation or edits.
- Outside the hot files explicitly assigned to J2, I changed `backend/open_webui/main.py` and `backend/open_webui/utils/middleware.py`. They are necessary to carry and tee the child forwarder through the existing completion lifecycle without rewriting it.
