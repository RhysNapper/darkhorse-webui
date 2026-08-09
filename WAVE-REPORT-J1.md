# WAVE report — J1 plan confirmation gate

## Built

- Added the `propose_plan` built-in tool at the required `delegate_task`/`timer` anchor and registered it with the contract's dedicated append line.
- Reused the existing `__event_call__` Socket.IO acknowledgement path with a bounded timeout: the configured `WEBSOCKET_EVENT_CALLER_TIMEOUT` when positive, otherwise 900 seconds.
- Made every unavailable, disconnected, RPC-error, and timeout path fail open so the model can continue without waiting.
- Implemented the exact `plan:confirm` payload contract with `plan_<hex8>` IDs. Approval resumes work; Modify/deny tells the model to ask in plain text and submit a fresh plan.
- Persisted plan approval state in the assistant message's `meta.darkhorse.plan_approval` object without a migration. It stores the plan ID, chat ID, message ID, title, body, action labels, created timestamp, resolution state, outcome, and resolution timestamp.
- Added reload/reconnect rehydration for unresolved approval metadata in the active chat and idempotent, plan-ID-bound UI resolution.
- Added `PlanConfirmCard.svelte`: Markdown plan body, constrained scrollable card, close-to-deny action, payload-driven translated labels, Ctrl/Cmd+Enter approval, and Ctrl/Cmd+Escape modification. The parent component fails open if it unmounts while a callback is still pending.
- Added six focused backend tests for approval, denial, event error, timeout, no-event-call compatibility, and already-resolved ID no-op behavior.

## Deliberately not built

- No second blocking transport, socket handler, table, migration, or dependency.
- No editable plan object or same-turn edit path.
- No separate durable continuation/resume endpoint: the existing transport intentionally fails open after a lost Socket.IO callback, while the persisted metadata lets a reconnecting active chat re-render any state that remained unresolved.
- No frontend dependency installation or frontend compilation; `node_modules` is absent and the contract prohibits installing it.

## Validation

| Check | Result |
| --- | --- |
| `git diff --check` | Pass |
| Python compilation of the two changed backend modules and new test module | Pass |
| Required anchors and no migration changes | Pass |
| Focused pytest file | Not runnable: 0 tests started; process exited 1 before collection because `pytest` is not installed (`No module named pytest`) |
| Full backend pytest suite | Not runnable: 0 tests started; process exited 1 before collection for the same missing `pytest` module |
| Svelte check | Skipped: `node_modules` is absent; no packages installed |

Real pytest pass/fail count: 0 passed, 0 failed, 0 collected; both requested pytest invocations failed at runner startup because the sandbox lacks pytest. Six tests were added but remain unexecuted in this environment.

## Contract deviations and ownership

- Contract deviations: none.
- Database migration: none added.
- Files outside J1's implementation scope: none. The only supplemental file is `backend/open_webui/tests/tools/test_propose_plan.py`, added to satisfy the contract's required backend coverage; this report is the requested handoff artifact.
