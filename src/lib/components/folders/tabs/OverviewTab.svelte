<!--
  DarkHorse fork · Wave A (P4-core) + P4b polish

  Overview tab: Perplexity-parity layout
    - Left column: session filter tabs + session table
    - Right rail (collapsible): Summary card + Instructions card
    - Mobile (<md): rail collapses to stacked cards below the table
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';
	import { goto } from '$app/navigation';
	import dayjs from 'dayjs';
	import relativeTime from 'dayjs/plugin/relativeTime';

	import { getSharedFolderChats } from '$lib/apis/folders';
	import { getFolderDataExtensions, setFolderDataExtensions } from '$lib/apis/folders/darkhorse';
	import { generateOverviewSummary } from '$lib/apis/folders/darkhorse-p5';
	import { HOOK_SUMMARY_MARKER } from '$lib/components/folders/contract';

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

	// --- Right rail state ---
	let railCollapsed = false;

	$: ext = getFolderDataExtensions(folder);
	$: railCollapsed = !!ext.right_rail_collapsed;

	// --- Summary state ---
	let regeneratingSummary = false;

	// Sanity assert kept for lint/import stability
	console.assert(
		HOOK_SUMMARY_MARKER === '<!-- P5-hook: summary -->',
		'OverviewTab: HOOK_SUMMARY_MARKER drifted from contract.ts'
	);

	// --- Derived: filtered session list ---
	$: filteredSessions = sessions.filter((s) => {
		if (sessionFilter === 'archived') return !!s.archived;
		if (sessionFilter === 'yours') return true; // all shared-folder chats are user-scoped already
		return !s.archived;
	});

	async function loadSessions() {
		sessionsLoading = true;
		sessionsError = false;
		try {
			const res: any = await getSharedFolderChats(localStorage.token, folder.id, {}).catch(
				() => null
			);
			// Response shape can be either a plain array or an object with `.chats`
			const list: any[] = Array.isArray(res) ? res : res?.chats ?? [];
			sessions = list.map((c: any) => ({
				id: c.id,
				title: c.title ?? c.chat?.title ?? '(untitled)',
				updated_at: c.updated_at ?? c.updatedAt,
				created_at: c.created_at ?? c.createdAt,
				archived: !!(c.archived ?? c.chat?.archived),
				pinned: !!(c.pinned ?? c.chat?.pinned),
				user_id: c.user_id,
				tags: Array.isArray(c.tags) ? c.tags.map((t: any) => (typeof t === 'string' ? t : t?.name)) : []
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
		// Timestamps in OWUI are seconds since epoch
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
			// non-fatal — local toggle still holds until reload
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
	});
</script>

<div
	class="dh-overview-grid max-w-6xl mx-auto px-6 md:px-8 py-6 gap-8"
	data-dh-rail={railCollapsed ? 'collapsed' : 'open'}
>
	<!-- Main column: session table -->
	<div class="min-w-0 flex flex-col gap-4">
		<!-- Session filter tabs -->
		<div class="flex items-center gap-2">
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
				class="px-3 py-1.5 text-sm rounded-full border transition-colors {sessionFilter ===
				'yours'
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
			{#if railCollapsed}
				<button
					type="button"
					class="ml-auto px-3 py-1.5 text-xs rounded-md text-gray-500 hover:text-gray-800 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-850"
					on:click={toggleRail}
					title="Show details rail"
				>
					Show details
				</button>
			{/if}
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
				{:else}
					No sessions yet. Start a new chat while this project is selected.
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
	</div>

	<!-- Right rail: Summary + Instructions -->
	{#if !railCollapsed}
		<aside class="min-w-0 flex flex-col gap-6">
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
					<div class="text-sm text-gray-700 dark:text-gray-300 whitespace-pre-wrap leading-relaxed line-clamp-8">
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
