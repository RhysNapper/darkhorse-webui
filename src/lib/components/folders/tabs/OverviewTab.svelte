<!--
  DarkHorse fork · P4c (Overview-first)

  Perplexity-style Overview:
    - Left column: session filter chips + search + session table
    - Sticky composer at the bottom of the left column (new chat in this folder)
    - Right rail (collapsible): Summary + Instructions cards
    - Mobile (<md): rail stacks below main
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';
	import { goto } from '$app/navigation';
	import dayjs from 'dayjs';
	import relativeTime from 'dayjs/plugin/relativeTime';

	import { getSharedFolderChats } from '$lib/apis/folders';
	import { getFolderDataExtensions, setFolderDataExtensions } from '$lib/apis/folders/darkhorse';
	import { config, models, settings, selectedFolder as selectedFolderStore } from '$lib/stores';
	import { generateOverviewSummary } from '$lib/apis/folders/darkhorse-p5';
	import { HOOK_SUMMARY_MARKER } from '$lib/components/folders/contract';
	import ChevronDown from '$lib/components/icons/ChevronDown.svelte';

	dayjs.extend(relativeTime);

	export let folder: any;

	// --- Sessions state ---
	type SessionRow = {
		id: string;
		title: string;
		updated_at?: number;
		created_at?: number;
		archived?: boolean;
		pinned?: boolean;
		user_id?: string;
		tags?: string[];
	};

	let sessions: SessionRow[] = [];
	let sessionsLoading = true;
	let sessionsError = false;

	type SessionFilter = 'all' | 'yours' | 'archived';
	let sessionFilter: SessionFilter = 'all';
	let searchQuery = '';

	// --- Right rail state ---
	let railCollapsed = false;

	// --- Composer state (P4e) ---
	let composerText = '';
	let selectedModelId: string | null = null;
	let modelMenuOpen = false;
	let modelPicker: HTMLDivElement | undefined;

	$: availableModels = Array.isArray($models) ? $models.filter((model) => model?.id) : [];
	$: selectedModel = availableModels.find((model) => model.id === selectedModelId);
	$: modelLabel = selectedModel?.name ?? selectedModel?.id ?? 'Default model';

	// P5a-hotfix2: resolve the master default the same way OWUI's own chat entry
	// points do (see Chat.svelte / NoteEditor.svelte / Completions.svelte):
	//   user override   -> $settings.models[0]
	//   admin default   -> $config.default_models.split(',')[0]
	//   final fallback  -> first available model id
	// Only the *first* id is used, matching upstream single-model behavior.
	function resolveMasterDefaultId(): string | null {
		try {
			const userPick = $settings?.models?.[0];
			if (userPick && availableModels.some((m) => m.id === userPick)) return userPick;
			const adminPick = ($config?.default_models ?? '')
				.split(',')
				.map((s) => s.trim())
				.filter(Boolean)[0];
			if (adminPick && availableModels.some((m) => m.id === adminPick)) return adminPick;
		} catch (e) {
			console.error('OverviewTab: resolveMasterDefaultId failed', e);
		}
		return availableModels[0]?.id ?? null;
	}

	$: if (
		availableModels.length > 0 &&
		!availableModels.some((model) => model.id === selectedModelId)
	) {
		selectedModelId = resolveMasterDefaultId();
	}
	$: if (availableModels.length === 0) {
		modelMenuOpen = false;
	}

	function toggleModelMenu() {
		if (availableModels.length === 0) return;
		modelMenuOpen = !modelMenuOpen;
	}

	function selectModel(id: string) {
		selectedModelId = id;
		modelMenuOpen = false;
		try {
			localStorage.setItem('dh-overview-composer-model', id);
		} catch (e) {
			console.error('OverviewTab: failed to persist composer model', e);
		}
	}

	function submitComposer() {
		const text = composerText.trim();
		if (!text) return;
		try {
			// Keep folder selected across navigation — Chat.svelte attaches
			// folder_id = $selectedFolder?.id when creating the chat, then the
			// `q` param auto-submits the prompt through the real MessageInput.
			selectedFolderStore.set(folder);
			const modelParam =
				selectedModelId && availableModels.some((model) => model.id === selectedModelId)
					? `&model=${encodeURIComponent(selectedModelId)}`
					: '';
			goto(`/?q=${encodeURIComponent(text)}${modelParam}`);
		} catch (e) {
			console.error('OverviewTab: composer submit failed', e);
			toast.error('Could not start chat');
		}
	}

	function onComposerKeydown(e: KeyboardEvent) {
		if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
			e.preventDefault();
			submitComposer();
		}
	}

	$: ext = getFolderDataExtensions(folder);
	// P5a-hotfix: hydrate railCollapsed ONCE from folder.data — not reactively.
	// The old `$: railCollapsed = !!ext.right_rail_collapsed` reran on every folder
	// reassignment (including the one caused by toggleRail's own save), which
	// reverted the local click. OWUI upstream also occasionally strips unknown
	// data.* keys on PUT, so the server value could flip back to `undefined`
	// immediately after collapse. Now: mount-time hydration only; toggleRail owns writes.
	let railHydrated = false;
	$: if (!railHydrated && ext) {
		railCollapsed = !!ext.right_rail_collapsed;
		railHydrated = true;
	}

	// --- Summary state ---
	let regeneratingSummary = false;

	console.assert(
		HOOK_SUMMARY_MARKER === '<!-- P5-hook: summary -->',
		'OverviewTab: HOOK_SUMMARY_MARKER drifted from contract.ts'
	);

	// --- Derived: filtered + searched session list ---
	$: filteredSessions = sessions.filter((s) => {
		const inFilter =
			sessionFilter === 'archived'
				? !!s.archived
				: sessionFilter === 'yours'
					? !s.archived
					: !s.archived;
		if (!inFilter) return false;
		if (!searchQuery.trim()) return true;
		const q = searchQuery.toLowerCase();
		return (
			s.title.toLowerCase().includes(q) || (s.tags ?? []).some((t) => t.toLowerCase().includes(q))
		);
	});

	async function loadSessions() {
		sessionsLoading = true;
		sessionsError = false;
		try {
			const res: any = await getSharedFolderChats(localStorage.token, folder.id, {}).catch(
				() => null
			);
			const list: any[] = Array.isArray(res) ? res : (res?.chats ?? []);
			sessions = list.map((c: any) => ({
				id: c.id,
				title: c.title ?? c.chat?.title ?? '(untitled)',
				updated_at: c.updated_at ?? c.updatedAt,
				created_at: c.created_at ?? c.createdAt,
				archived: !!(c.archived ?? c.chat?.archived),
				pinned: !!(c.pinned ?? c.chat?.pinned),
				user_id: c.user_id,
				tags: Array.isArray(c.tags)
					? c.tags.map((t: any) => (typeof t === 'string' ? t : t?.name)).filter(Boolean)
					: []
			}));
		} catch (e) {
			console.error('OverviewTab: failed to load sessions', e);
			sessionsError = true;
			sessions = [];
		} finally {
			sessionsLoading = false;
		}
	}

	function openSession(id: string) {
		try {
			goto(`/c/${id}`);
		} catch (e) {
			console.error('OverviewTab: failed to open session', e);
		}
	}

	function formatWhen(ts: number | undefined): string {
		if (!ts) return '—';
		const ms = ts > 1e12 ? ts : ts * 1000;
		return dayjs(ms).fromNow();
	}

	async function regenerateSummary() {
		if (regeneratingSummary) return;
		regeneratingSummary = true;
		try {
			const text = await generateOverviewSummary(folder.id, { force: true });
			if (text) {
				folder = {
					...folder,
					data: {
						...(folder?.data ?? {}),
						overview_summary: text,
						overview_summary_generated_at: new Date().toISOString()
					}
				};
				toast.success('Summary regenerated');
			} else {
				toast.error('Could not generate summary');
			}
		} catch (e) {
			console.error('OverviewTab: summary regen failed', e);
			toast.error('Could not generate summary');
		} finally {
			regeneratingSummary = false;
		}
	}

	async function toggleRail() {
		const next = !railCollapsed;
		railCollapsed = next;
		try {
			const updated = await setFolderDataExtensions(localStorage.token, folder, {
				right_rail_collapsed: next
			});
			if (updated) folder = updated;
		} catch (e) {
			console.error('OverviewTab: failed to persist rail state', e);
		}
	}

	function goToSettings() {
		try {
			window.location.hash = '#settings';
		} catch (e) {
			console.error('OverviewTab: failed to switch to settings', e);
		}
	}

	onMount(() => {
		loadSessions();

		try {
			selectedModelId = localStorage.getItem('dh-overview-composer-model');
		} catch (e) {
			console.error('OverviewTab: failed to read composer model', e);
		}

		const closeModelMenuOnOutsideClick = (event: MouseEvent) => {
			if (modelMenuOpen && event.target instanceof Node && !modelPicker?.contains(event.target)) {
				modelMenuOpen = false;
			}
		};
		const closeModelMenuOnEscape = (event: KeyboardEvent) => {
			if (event.key === 'Escape') modelMenuOpen = false;
		};

		window.addEventListener('click', closeModelMenuOnOutsideClick);
		window.addEventListener('keydown', closeModelMenuOnEscape);

		return () => {
			window.removeEventListener('click', closeModelMenuOnOutsideClick);
			window.removeEventListener('keydown', closeModelMenuOnEscape);
		};
	});
</script>

<div
	class="dh-overview-grid max-w-6xl mx-auto px-6 md:px-8 py-6"
	data-dh-rail={railCollapsed ? 'collapsed' : 'open'}
>
	<!-- Main column -->
	<div class="dh-overview-main min-w-0 flex flex-col gap-4">
		<!-- Session filter chips + search -->
		<div class="flex items-center gap-2 flex-wrap">
			<button
				type="button"
				class="px-3 py-1.5 text-sm rounded-full border transition-colors {sessionFilter === 'all'
					? 'bg-gray-100 dark:bg-gray-800 border-gray-200 dark:border-gray-700 text-gray-900 dark:text-white'
					: 'border-transparent text-gray-500 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-850'}"
				on:click={() => (sessionFilter = 'all')}
			>
				All
			</button>
			<button
				type="button"
				class="px-3 py-1.5 text-sm rounded-full border transition-colors {sessionFilter === 'yours'
					? 'bg-gray-100 dark:bg-gray-800 border-gray-200 dark:border-gray-700 text-gray-900 dark:text-white'
					: 'border-transparent text-gray-500 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-850'}"
				on:click={() => (sessionFilter = 'yours')}
			>
				Your sessions
			</button>
			<button
				type="button"
				class="px-3 py-1.5 text-sm rounded-full border transition-colors {sessionFilter ===
				'archived'
					? 'bg-gray-100 dark:bg-gray-800 border-gray-200 dark:border-gray-700 text-gray-900 dark:text-white'
					: 'border-transparent text-gray-500 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-850'}"
				on:click={() => (sessionFilter = 'archived')}
			>
				Archived
			</button>

			<div class="ml-auto flex items-center gap-2">
				<div class="relative">
					<input
						type="text"
						placeholder="Search sessions…"
						bind:value={searchQuery}
						class="pl-8 pr-3 py-1.5 text-sm rounded-lg border border-transparent bg-gray-50 dark:bg-gray-850 hover:border-gray-200 dark:hover:border-gray-800 focus:border-gray-300 dark:focus:border-gray-700 focus:outline-none w-48"
					/>
					<svg
						xmlns="http://www.w3.org/2000/svg"
						viewBox="0 0 24 24"
						fill="none"
						stroke="currentColor"
						stroke-width="2"
						stroke-linecap="round"
						stroke-linejoin="round"
						class="w-4 h-4 absolute left-2 top-1/2 -translate-y-1/2 opacity-50 pointer-events-none"
					>
						<circle cx="11" cy="11" r="7" />
						<path d="M21 21l-4.35-4.35" />
					</svg>
				</div>
				{#if railCollapsed}
					<button
						type="button"
						class="px-3 py-1.5 text-xs rounded-md text-gray-500 hover:text-gray-800 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-850"
						on:click={toggleRail}
						title="Show details rail"
					>
						Show details
					</button>
				{/if}
			</div>
		</div>

		<!-- Session table -->
		{#if sessionsLoading}
			<div class="py-12 text-sm opacity-60 text-center">Loading sessions…</div>
		{:else if sessionsError}
			<div class="py-12 text-sm opacity-60 text-center">
				Couldn't load sessions for this project.
			</div>
		{:else if filteredSessions.length === 0}
			<div class="py-12 text-sm opacity-60 text-center">
				{#if sessionFilter === 'archived'}
					No archived sessions.
				{:else if searchQuery.trim()}
					No sessions match "{searchQuery}".
				{:else}
					No sessions yet. Start one below.
				{/if}
			</div>
		{:else}
			<div class="flex flex-col divide-y divide-gray-100 dark:divide-gray-850">
				{#each filteredSessions as s (s.id)}
					<button
						type="button"
						class="flex items-center gap-4 py-3 px-2 -mx-2 rounded-lg text-left hover:bg-gray-50 dark:hover:bg-gray-850 transition-colors"
						on:click={() => openSession(s.id)}
					>
						<div class="min-w-0 flex-1">
							<div class="flex items-center gap-2">
								<span class="truncate text-sm font-medium text-gray-900 dark:text-white">
									{s.title}
								</span>
								{#if s.pinned}
									<span
										class="shrink-0 text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded bg-purple-100 dark:bg-purple-900/40 text-purple-700 dark:text-purple-300"
										>Pinned</span
									>
								{/if}
								{#if s.archived}
									<span
										class="shrink-0 text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-500 dark:text-gray-400"
										>Archived</span
									>
								{/if}
							</div>
							{#if s.tags && s.tags.length > 0}
								<div class="mt-1 flex flex-wrap gap-1">
									{#each s.tags.slice(0, 4) as tag}
										<span
											class="text-[11px] px-1.5 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-500 dark:text-gray-400"
										>
											{tag}
										</span>
									{/each}
								</div>
							{/if}
						</div>
						<div class="shrink-0 text-xs text-gray-500 dark:text-gray-400 whitespace-nowrap">
							{formatWhen(s.updated_at ?? s.created_at)}
						</div>
					</button>
				{/each}
			</div>
		{/if}

		<!-- P4e: Perplexity-style composer, sticky at the bottom of the main
		     column. On submit we keep the folder selected and navigate to
		     `/?q={prompt}` — OWUI's Chat landing auto-submits `q` (submit
		     defaults to true), giving the full MessageInput experience (tools,
		     model picker, attachments) with the chat scoped to this folder. -->
		<!-- P5a-hotfix: `mt-6` gives the composer breathing room from the session
		     table above; the ancestor `.dh-overview-grid` grid gap already keeps
		     it clear of the right rail. -->
		<div class="dh-composer sticky bottom-0 pt-2 pb-4 -mb-6 mt-6">
			<div
				class="rounded-2xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-lg p-3 flex flex-col gap-2"
			>
				<textarea
					bind:value={composerText}
					placeholder={`Start a new chat in ${folder?.name ?? 'this project'}…`}
					rows="2"
					on:keydown={onComposerKeydown}
					class="w-full resize-none bg-transparent text-sm focus:outline-none placeholder:opacity-50"
				></textarea>
				<div class="flex items-center justify-between gap-2">
					<span class="text-xs opacity-40">
						Enter to send · opens the full chat (tools, models, attachments) in this project
					</span>
					<div class="flex items-center gap-2 shrink-0">
						<div class="relative" bind:this={modelPicker}>
							<button
								type="button"
								disabled={availableModels.length === 0}
								on:click={toggleModelMenu}
								class="inline-flex max-w-36 items-center gap-1 text-xs px-2.5 py-1 rounded-full border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 hover:bg-gray-50 dark:hover:bg-gray-850 text-gray-700 dark:text-gray-300 disabled:cursor-not-allowed disabled:opacity-50"
								aria-haspopup="menu"
								aria-expanded={modelMenuOpen}
								title={modelLabel}
							>
								<span class="truncate">{modelLabel}</span>
								<ChevronDown className="size-3 shrink-0 opacity-60" />
							</button>
							{#if modelMenuOpen}
								<div
									class="absolute bottom-full mb-1 right-0 z-20 max-h-60 w-56 overflow-y-auto rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-1 shadow-lg"
									role="menu"
								>
									{#each availableModels as model (model.id)}
										<button
											type="button"
											role="menuitemradio"
											aria-checked={selectedModelId === model.id}
											on:click={() => selectModel(model.id)}
											class="flex w-full items-center justify-between gap-3 rounded-lg px-3 py-1.5 text-left text-xs hover:bg-gray-100 dark:hover:bg-gray-850 cursor-pointer {selectedModelId ===
											model.id
												? 'bg-gray-100 dark:bg-gray-850 text-gray-900 dark:text-white'
												: 'text-gray-700 dark:text-gray-300'}"
										>
											<span class="truncate">{model.name ?? model.id}</span>
											{#if selectedModelId === model.id}
												<span class="shrink-0 opacity-60" aria-hidden="true">✓</span>
											{/if}
										</button>
									{/each}
								</div>
							{/if}
						</div>
						<button
							type="button"
							disabled={!composerText.trim()}
							on:click={submitComposer}
							class="px-4 py-1.5 text-sm rounded-lg text-white disabled:opacity-40 transition-colors"
							style="background: var(--dh-accent-strong);"
						>
							Send
						</button>
					</div>
				</div>
			</div>
		</div>
	</div>

	<!-- Right rail: Summary + Instructions -->
	{#if !railCollapsed}
		<aside class="dh-overview-rail min-w-0 flex flex-col gap-6">
			<div class="flex items-center justify-end">
				<button
					type="button"
					class="text-xs px-2 py-1 rounded-md text-gray-500 hover:text-gray-800 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-850"
					on:click={toggleRail}
					title="Collapse details rail"
				>
					Hide details
				</button>
			</div>

			<!-- Summary card -->
			<div>
				<div class="flex items-center justify-between mb-2">
					<h2 class="text-sm font-semibold text-gray-900 dark:text-white">Summary</h2>
					<button
						type="button"
						class="text-xs px-2 py-1 rounded-md text-gray-500 hover:text-gray-800 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-850 disabled:opacity-50"
						disabled={regeneratingSummary}
						on:click={regenerateSummary}
					>
						{regeneratingSummary ? 'Generating…' : ext.overview_summary ? 'Regenerate' : 'Generate'}
					</button>
				</div>
				<!-- P5-hook: summary — integrated (Wave B: generateOverviewSummary) -->
				{#if ext.overview_summary}
					<div class="text-sm text-gray-700 dark:text-gray-300 whitespace-pre-wrap leading-relaxed">
						{ext.overview_summary}
					</div>
					{#if ext.overview_summary_generated_at}
						<div class="text-xs opacity-40 mt-2">
							Updated {dayjs(ext.overview_summary_generated_at).fromNow()}
						</div>
					{/if}
				{:else}
					<div class="text-sm opacity-60">
						No summary yet. Click Generate to have gemini-flash summarize this project.
					</div>
				{/if}
			</div>

			<!-- Instructions card -->
			<div>
				<div class="flex items-center justify-between mb-2">
					<h2 class="text-sm font-semibold text-gray-900 dark:text-white">Instructions</h2>
					<button
						type="button"
						class="text-xs px-2 py-1 rounded-md text-gray-500 hover:text-gray-800 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-850"
						on:click={goToSettings}
					>
						Edit
					</button>
				</div>
				{#if ext.system_prompt}
					<div
						class="text-sm text-gray-700 dark:text-gray-300 whitespace-pre-wrap leading-relaxed line-clamp-8"
					>
						{ext.system_prompt}
					</div>
				{:else}
					<div class="text-sm opacity-60">
						No custom instructions. Add a system prompt in Settings to steer chats in this project.
					</div>
				{/if}
			</div>
		</aside>
	{/if}
</div>

<style>
	/* P5a-hotfix: two-column grid for the Overview tab.
	   Previously .dh-overview-grid/.dh-overview-main/.dh-overview-rail were
	   pure class names with no CSS rules — the rail rendered BELOW main as
	   a normal block, right beneath the sticky composer, which is why
	   "Hide details" ended up crowding Send.

	   Rules:
	   - Open state: main 1fr, rail 320px, 2rem gap.
	   - Collapsed state: single column (main only).
	   - Narrow viewports (≤ 900px): stack vertically. */
	.dh-overview-grid {
		display: grid;
		grid-template-columns: minmax(0, 1fr) 320px;
		gap: 2rem;
		align-items: start;
	}
	.dh-overview-grid[data-dh-rail='collapsed'] {
		grid-template-columns: minmax(0, 1fr);
	}
	.dh-overview-rail {
		position: sticky;
		top: 1rem;
		align-self: start;
	}
	@media (max-width: 900px) {
		.dh-overview-grid,
		.dh-overview-grid[data-dh-rail='collapsed'] {
			grid-template-columns: minmax(0, 1fr);
		}
		.dh-overview-rail {
			position: static;
		}
	}
</style>
