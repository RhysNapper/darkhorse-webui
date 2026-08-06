<!--
  DarkHorse fork · Wave A (P4-core) + P4b + P4c

  Project (folder) page shell.
    - Hero header: icon + name + description
    - Sticky tab bar (Overview / Files / Brain / Settings)
    - Content: whichever tab is active, eager-imported (no dynamic import
      timing issues; keeps Settings from hanging on "Loading…" if a chunk
      fails to load).

  Active tab is derived from `location.hash` (source of truth), updated via
  `history.replaceState` on click so switching tabs never triggers a
  SvelteKit navigation / reload.
-->
<script lang="ts">
	import { onDestroy, onMount } from 'svelte';

	import {
		PROJECT_TABS,
		DEFAULT_TAB,
		HOOK_BRAIN_TAB_MARKER,
		type ProjectTab
	} from '$lib/components/folders/contract';
	import {
		getActiveTabFromHash,
		setActiveTabHash,
		getFolderDataExtensions
	} from '$lib/apis/folders/darkhorse';

	// P4c: eager imports (no dynamic import()). Bundle size delta is
	// negligible since all four tabs are always in the folder chunk anyway.
	import OverviewTab from '$lib/components/folders/tabs/OverviewTab.svelte';
	import FilesTab from '$lib/components/folders/tabs/FilesTab.svelte';
	import BrainTab from '$lib/components/folders/tabs/BrainTab.svelte';
	import SettingsTab from '$lib/components/folders/tabs/SettingsTab.svelte';

	export let folder: any;

	let activeTab: ProjectTab = DEFAULT_TAB;

	// Sanity assert for the P5-hook marker (keeps import lint-active).
	console.assert(
		HOOK_BRAIN_TAB_MARKER === '<!-- P5-hook: brain-tab -->',
		'ProjectTabs: HOOK_BRAIN_TAB_MARKER drifted from contract.ts'
	);

	const TAB_LABELS: Record<ProjectTab, string> = {
		overview: 'Overview',
		files: 'Files',
		brain: 'Brain',
		settings: 'Settings',
		chat: 'Chat' // unused after P4c but kept for type completeness
	};

	$: ext = getFolderDataExtensions(folder);

	function readHash() {
		const t = getActiveTabFromHash(typeof window !== 'undefined' ? window.location.hash : '');
		// Post-P4c: if a stale #chat hash lingers, coerce back to overview.
		activeTab = (PROJECT_TABS as string[]).includes(t) ? t : DEFAULT_TAB;
	}

	function selectTab(tab: ProjectTab) {
		console.log('[DarkHorse] tab clicked:', tab);
		if (tab === activeTab) return;
		activeTab = tab;
		try {
			setActiveTabHash(tab);
		} catch (e) {
			console.error('ProjectTabs: setActiveTabHash failed', e);
		}
	}

	function onHashChange() {
		readHash();
	}

	onMount(() => {
		readHash();
		window.addEventListener('hashchange', onHashChange);
	});

	onDestroy(() => {
		if (typeof window !== 'undefined') {
			window.removeEventListener('hashchange', onHashChange);
		}
	});
</script>

<div data-dh-project-page class="w-full h-full flex flex-col overflow-hidden">
	<div class="flex-1 overflow-auto">
		<!-- Project header -->
		<div data-dh-project-header class="max-w-6xl mx-auto px-6 md:px-8 pt-8 pb-4">
			<div class="flex items-start gap-4">
				<div
					class="shrink-0 w-14 h-14 rounded-2xl flex items-center justify-center"
					style="background: linear-gradient(135deg, var(--dh-accent) 0%, var(--dh-accent-strong) 100%);"
				>
					<svg
						xmlns="http://www.w3.org/2000/svg"
						viewBox="0 0 24 24"
						fill="none"
						stroke="white"
						stroke-width="2"
						stroke-linecap="round"
						stroke-linejoin="round"
						class="w-6 h-6"
					>
						<path
							d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"
						/>
					</svg>
				</div>
				<div class="min-w-0 flex-1">
					<h1
						class="text-2xl md:text-3xl font-semibold text-gray-900 dark:text-white truncate"
						title={folder?.name}
					>
						{folder?.name ?? 'Project'}
					</h1>
					{#if ext.description}
						<p class="mt-1 text-sm text-gray-600 dark:text-gray-400 line-clamp-2">
							{ext.description}
						</p>
					{:else}
						<p class="mt-1 text-sm opacity-40 italic">No description — add one in Settings.</p>
					{/if}
				</div>
			</div>
		</div>

		<!-- Sticky tab bar (P4d: relative positioning + explicit z-index /
		     pointer-events, in case a sibling was intercepting clicks) -->
		<div
			data-dh-tab-bar
			class="sticky top-0 z-30 bg-white dark:bg-gray-900 border-b border-gray-100 dark:border-gray-850"
			style="pointer-events: auto;"
		>
			<div class="max-w-6xl mx-auto px-6 md:px-8">
				<div class="flex items-center gap-1" style="pointer-events: auto;">
					{#each PROJECT_TABS as tab}
						<button
							type="button"
							data-dh-tab={tab}
							data-dh-active={activeTab === tab ? 'true' : 'false'}
							style="pointer-events: auto; cursor: pointer;"
							class="px-4 py-3 text-sm font-medium transition-colors relative z-10 {activeTab === tab
								? 'text-gray-900 dark:text-white'
								: 'text-gray-500 dark:text-gray-400 hover:text-gray-800 dark:hover:text-gray-200'}"
							on:click|stopPropagation={() => selectTab(tab)}
						>
							{TAB_LABELS[tab]}
						</button>
					{/each}
				</div>
			</div>
		</div>

		<!-- Tab content (eager imports; no loading placeholder) -->
		<div data-dh-tab-content>
			<!-- P5-hook: brain-tab — integrated (Wave B: BrainTab.svelte) -->
			{#if activeTab === 'overview'}
				<OverviewTab {folder} />
			{:else if activeTab === 'files'}
				<FilesTab {folder} />
			{:else if activeTab === 'brain'}
				<BrainTab {folder} />
			{:else if activeTab === 'settings'}
				<SettingsTab {folder} />
			{:else}
				<div class="max-w-6xl mx-auto px-6 md:px-8 py-8 opacity-60">
					Unknown tab. <button
						type="button"
						class="underline"
						on:click={() => selectTab('overview')}>Go to Overview</button
					>
				</div>
			{/if}
		</div>
	</div>
</div>
