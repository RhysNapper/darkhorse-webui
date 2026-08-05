# Darkhorse upgrade runbook

How to sync a new upstream OWUI tag into the `darkhorse` branch.

**Target budget:** ~1 hour per upstream tag (per `local-ai-stack/plans/04-master-plan.md` §7).

**Prerequisites**

- Clean working tree on `darkhorse`.
- `upstream` remote set to `https://github.com/open-webui/open-webui.git` (auto-configured by `gh repo fork`).
- Latest `PATCHES.md` reviewed — you're about to replay every entry.

## Ritual

### 1. Pull the tag

```bash
git checkout darkhorse
git fetch --tags upstream
git tag -l 'v*' --sort=-v:refname | head -5   # confirm the new tag is present
NEW_TAG=vX.Y.Z                                  # set the target tag
```

### 2. Branch off a merge attempt

```bash
git checkout -b darkhorse-upgrade-$NEW_TAG darkhorse
git merge --no-ff --no-commit $NEW_TAG
```

### 3. Resolve conflicts using PATCHES.md as the map

For every conflict, find the matching entry in `PATCHES.md`. If the entry's `Upgrade note` says:

- **"drop if upstream ships equivalent"** — accept upstream, delete the PATCHES entry, note the removal in the merge commit.
- **"re-apply"** — take our side (or hand-port the change onto the new upstream context), keep the entry.
- **no matching entry** — stop. Either we have an undocumented patch (add the entry now) or the conflict is upstream-only (accept upstream).

Files that always belong to us (never conflict-resolved to upstream): `PATCHES.md`, `docs/upgrade-runbook.md`, `.github/workflows/ghcr-build.yml`, anything under `static/darkhorse.*` or `src/darkhorse/`.

### 4. Verify

```bash
# Repo-level
git status                                      # no unresolved paths
git diff --check                                # no whitespace bombs

# Build (locally or via CI — CI is authoritative)
docker build -t darkhorse-webui:$NEW_TAG .

# Smoke (against local-ai-stack)
# 1. In local-ai-stack: swap compose image tag to darkhorse-webui:$NEW_TAG
# 2. Force-recreate OWUI container (never restart — see project rules)
# 3. Confirm chat works, filters load, Brain filter fail-open unchanged
```

### 5. Land the upgrade

```bash
git commit                                      # merge commit; message = "Sync upstream $NEW_TAG"
git checkout darkhorse
git merge --ff-only darkhorse-upgrade-$NEW_TAG
git branch -d darkhorse-upgrade-$NEW_TAG
```

Push under an explicit confirmation.

### 6. Tag the darkhorse release

```bash
git tag darkhorse-$NEW_TAG
git push origin darkhorse darkhorse-$NEW_TAG    # after confirmation
```

CI publishes `ghcr.io/rhysnapper/darkhorse-webui:darkhorse-$NEW_TAG` and `:latest`.

## Escape hatches

- **Merge is a bloodbath.** Abort (`git merge --abort`), open a fresh session, run this as a proper `plans/XX-upgrade-<tag>.md` unit through plan-gate.
- **Upstream changed the filter contract, function API, or middleware entry point.** Do not force the merge — stop, open a research pass, and cross-check the Brain filter and any local-ai-stack functions before deciding to skip the tag or hand-port.
- **CI fails on the new tag.** Fix in a follow-up PR against `darkhorse`; do not push a broken image to GHCR `:latest`.

## Rules restated

- No push without explicit confirmation.
- No changes to `local-ai-stack` compose without a matching plan unit.
- If in doubt, keep the OWUI version and open a plan.
