# Darkhorse patches

Running log of every local modification on top of upstream `open-webui/open-webui`.

## Discipline (non-negotiable)

- **Add, don't edit.** New files preferred; changes to upstream files must be minimal and surgical.
- **Every patch = one entry here.** Entry lands in the same commit as the patch. No exceptions.
- **Every patch is reversible.** Note the exact files, lines, and reason so a future upgrade can re-apply or drop it.
- **No cosmetic changes to upstream files.** CSS overrides live in new files (`static/darkhorse.css`, `app.css` additions kept to `/* darkhorse: ... */` guarded blocks).
- **No behavior change without a reason line.** "Because it looks better" is not a reason; link a plan unit (e.g. `plans/04-master-plan.md#p3`).

## Entry template

```
### YYYY-MM-DD — <short slug> — <plan unit id>
- Files: <paths>
- Kind: add | modify | delete
- Reason: <one-liner + plan/session reference>
- Upgrade note: <how to re-apply on next OWUI tag, or "drop if upstream ships equivalent">
```

## Log

### 2026-08-05 — bootstrap — P2
- Files: `PATCHES.md`, `docs/upgrade-runbook.md`, `.github/workflows/ghcr-build.yml`
- Kind: add
- Reason: P2 bootstrap per `local-ai-stack/plans/04-master-plan.md` — patch-fork infrastructure only, no OWUI code touched.
- Upgrade note: These three files travel with `darkhorse` across every upstream sync; never live upstream.

### 2026-08-06 — enable-node-heap-4gb — P2 (CI fix)
- Files: `Dockerfile` (line 31)
- Kind: modify
- Reason: GitHub-hosted `ubuntu-latest` runners have ~7 GB RAM. Node's default ~2 GB heap causes `npm run build` (vite bundling of the OWUI frontend) to abort with SIGABRT during `pyodide:fetch && vite build`. Uncommenting the existing `ENV NODE_OPTIONS="--max-old-space-size=4096"` (already present as a comment upstream at line 31) lets the build complete. Ref: `local-ai-stack/plans/04-master-plan.md` P2 tail; failed run https://github.com/RhysNapper/darkhorse-webui/actions/runs/31013003667.
- Upgrade note: Upstream left this line as a comment because their maintainers build on higher-memory machines. On any upstream tag sync, re-apply by ensuring line 31 remains uncommented; drop this patch if upstream ships the env active or moves the frontend build to a different runner size.
