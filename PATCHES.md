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

### 2026-08-06 — bump-node-heap-4096-to-8192 — P2 (CI fix follow-up)

- Files: `Dockerfile` (line 31)
- Kind: modify
- Reason: The 4096 MB heap from the prior patch let the build progress from default ~2 GB to a new 4 GB ceiling, but vite's `rendering chunks` phase hits ~3900 MB and OOMs again (run https://github.com/RhysNapper/darkhorse-webui/actions/runs/31019684600 died at ~3m 45s with `Ineffective mark-compacts near heap limit`). `ubuntu-latest` runners have 16 GB RAM, so 8 GB heap is safe. Ref: `local-ai-stack/plans/04-master-plan.md` P2 tail.
- Upgrade note: On upstream sync, keep line 31 at `--max-old-space-size=8192` unless upstream ships equivalent or moves the frontend build to a larger runner. Consider reverting to 4096 if OWUI ever ships a chunking config that lowers peak memory.

### 2026-08-06 — p3-palette-and-contract — P3 + P4/P5 pre-work

- Files: `static/darkhorse.css` (add), `src/lib/components/folders/contract.ts` (add), `src/app.html` (modify, +1 line)
- Kind: add + modify (single line in `app.html`)
- Reason: P3 CSS palette (DarkHorse purple/gold accent, project page background wash, code block palette). Contract file locks the P4/P5 wave interface (ProjectTab type, FolderDataExtensions, hook markers) before parallel waves branch. `app.html` gets one new `<link>` after the existing `custom.css` line. Ref: `local-ai-stack/plans/04-master-plan.md` P3/P4/P5 stage 4.
- Upgrade note: On upstream sync, re-apply the single `<link>` insertion in `src/app.html` if lost. `static/` and `src/lib/components/folders/` are DarkHorse-only paths and never conflict.

### 2026-08-06 — projects-tab-shell — P4 + P5 waves integrated

- Files: 8 new + 1 modified (`src/routes/(app)/folders/[folderId]/+page.svelte`, +6/-2). New files under `src/lib/components/folders/`, `src/lib/components/folders/tabs/`, and `src/lib/apis/folders/darkhorse.ts` + `darkhorse-p5.ts`.
- Kind: mostly add; single upstream modification is the folder route swapping `<Chat />` for `<ProjectTabs />`.
- Reason: Wave A (P4-core) delivered the 5-tab Project shell (Overview/Files/Brain/Settings/Chat) with hash routing and fail-open dynamic imports; Wave B (P5-brain) delivered the Brain tab (mem0 read via `POST /api/v1/functions/list_folder_memories/run`, fail-open) and Overview auto-summary via `cloud/gemini-flash`. Parent agent trial-merged additively and wired the two `<!-- P5-hook: ... -->` markers in Wave A files to import Wave B's `BrainTab.svelte` and `generateOverviewSummary`. Zero new npm deps. Zero backend routes. Zero DB changes. All state stashed in `folder.data` JSON. Ref: `local-ai-stack/plans/04-master-plan.md` P4 + P5.
- Upgrade note: On upstream sync, re-apply the single `<ProjectTabs folder={$selectedFolder} />` swap in `+page.svelte`. Everything else is add-only. `src/lib/components/folders/tabs/`, `contract.ts`, `darkhorse.ts`, `darkhorse-p5.ts`, `BrainTab.svelte` are DarkHorse-only paths and never conflict.
- Ops artifact (not in fork tree): `/home/user/workspace/p1_artifacts/list_folder_memories.py` — install on machine via install-functions.py to enable Brain tab.

### 2026-08-06 — p4b-projects-ui-polish — P4b

- Files: `src/lib/components/folders/ProjectTabs.svelte` (rewrite layout), `src/lib/components/folders/tabs/OverviewTab.svelte` (rewrite for sessions table + right rail), `src/lib/components/folders/contract.ts` (+1 optional field), `static/darkhorse.css` (+ ~35 lines).
- Kind: modify (all files DarkHorse-only)
- Reason: Live smoke on `dcb450f` exposed Perplexity-parity gaps: tab bar jammed to left edge with no top clearance and colliding with sidebar toggle area; no project hero header (icon + name + description); no session list on Overview (Perplexity shows one); Summary block orphaned in a giant vertical strip; no right-hand context/instructions rail. P4b adds a hero header (purple gradient icon tile + name + description), moves the tab bar into a `max-w-6xl` container with proper gutters, adds a Perplexity-style session table with All/Yours/Archived filter chips (data from existing `getSharedFolderChats`, row click navigates to `/c/{id}`), and adds a collapsible right rail with Summary + Instructions cards. Rail collapse state persists via new optional `right_rail_collapsed` field on `FolderDataExtensions` (additive; backward compatible). Ref: `local-ai-stack/plans/04-master-plan.md` P4b.
- Upgrade note: All files are DarkHorse-only paths (never conflict on upstream sync). If upstream ever ships a project/folder overview page, drop `ProjectTabs.svelte` + `tabs/OverviewTab.svelte` and re-evaluate.

### 2026-08-06 — p4c-overview-first — P4c

- Files: `src/lib/components/folders/contract.ts` (drop 'chat' from PROJECT_TABS), `src/lib/components/folders/ProjectTabs.svelte` (eager tab imports; drop chat case), `src/lib/components/folders/tabs/OverviewTab.svelte` (add composer + search; fix grid via grid-template-areas), `src/lib/apis/folders/darkhorse.ts` (+ `startFolderChat` helper), `static/darkhorse.css` (fix .dh-overview-grid grid-template-areas; composer polish).
- Kind: modify (all files DarkHorse-only)
- Reason: P4b screenshot revealed remaining gaps: Settings tab hung on "Loading…" (dynamic import chunk failure), 2-col grid stacked vertically (Tailwind arbitrary values didn't apply reliably), Chat tab rendered a duplicate `<Chat />` layout that collided with the tab shell. P4c switches to Perplexity-parity Overview-first shape: chat lives inline on Overview via a `startFolderChat` composer that creates a new chat scoped to the folder and navigates to it, so the standalone Chat tab is unnecessary and gets dropped from PROJECT_TABS. Grid is rewritten with `grid-template-areas` so main and rail columns are unambiguously assigned. Tab imports are eager (no `import()`) — bundle size delta is negligible since all four tabs already ship in the folder chunk. Ref: `local-ai-stack/plans/04-master-plan.md` P4c.
- Upgrade note: All files DarkHorse-only. `ChatTab.svelte` remains on disk (unreferenced) as a rollback breadcrumb — remove from `PROJECT_TABS` re-adds it.

### 2026-08-06 — p4d-overview-cta-and-tab-fixes — P4d

- Files: `src/lib/components/folders/ProjectTabs.svelte` (harden tab bar clickability), `src/lib/components/folders/tabs/OverviewTab.svelte` (revert inline composer, add "Start new chat in this project" CTA that routes to `/` with `selectedFolder` set).
- Kind: modify (all files DarkHorse-only)
- Reason: P4c Overview composer was too thin — no model picker, no tools, no attachments. Rebuilding a composer with full parity against OWUI's MessageInput (40+ props, chat state, tool wiring) is out of scope for a polish patch. Instead, replace the inline composer with an "Open new chat in this project" CTA that sets the folder store and navigates to `/`. Chat.svelte on root already renders the full landing page with the real MessageInput (model picker, tools, web search, file uploads) and attaches `folder_id = $selectedFolder?.id` when creating chats (line 3162 of Chat.svelte), so the chat lands in this project natively. Also: harden Settings-tab clickability with explicit `pointer-events: auto`, higher z-index, cursor, `stopPropagation` on click, and temporary console.log so the next screenshot confirms clicks reach the handler if there's still an issue. Ref: `local-ai-stack/plans/04-master-plan.md` P4d.
- Upgrade note: All files DarkHorse-only. `startFolderChat` helper in `darkhorse.ts` is now unused but retained — it's a working folder-scoped chat-creation helper that other DarkHorse features can call.

### 2026-08-06 — p4e-settings-crash-and-composer — P4e

- Files: `src/lib/components/folders/tabs/SettingsTab.svelte` (fix mount crash), `src/routes/(app)/folders/[folderId]/+page.svelte` (stop nulling selectedFolder on destroy), `src/lib/components/folders/tabs/OverviewTab.svelte` (sticky-bottom composer routes to `/?q=`), `src/lib/components/folders/ProjectTabs.svelte` (remove debug log).
- Kind: modify (all files DarkHorse-only)
- Reason: Root cause of the "Settings unclickable" defect found via screenshot: the tab button DID activate (highlight moved) but SettingsTab crashed on mount — `$: ext = getFolderDataExtensions(folder)` is a reactive statement that doesn't run until after script init, so `let description = ext.description` executed while `ext` was undefined → TypeError → Svelte aborted the DOM swap, leaving the previous tab's content visible. Fixed by snapshotting `const ext = ...` at init (intentional: the form should not live-update mid-edit). Same bug explains the original P4b "Loading…" hang. Second defect: the P4d CTA "pulled you out of the space" because the folder page nulled `selectedFolder` in onDestroy, killing folder context during the navigation to `/`. Removed the onDestroy clear — Chat.svelte clears it after chat creation and the sidebar New Chat button clears it too. Composer restored on Overview (Perplexity parity), sticky at the bottom of the main column; submit navigates to `/?q={prompt}` which OWUI auto-submits through the real MessageInput with folder context intact — full tools/model picker/attachments on the resulting chat, no custom chat plumbing. Ref: `local-ai-stack/plans/04-master-plan.md` P4e.
- Upgrade note: All files DarkHorse-only. The `?q=` auto-submit contract lives in upstream `Chat.svelte` (`submit` param defaults to true) — if upstream changes that default, add `&submit=true` to the composer's goto.
