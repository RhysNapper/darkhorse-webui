<!--
  DarkHorse fork · Wave A (P4-core) + P4b polish

  Project (folder) page shell. Layout:
    - Project header (icon + name + description, top of page)
    - Sticky tab bar directly under the header
    - Content area below tab bar (max-width container, gutter, breathing room)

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

	export let folder: any;

	let activeTab: ProjectTab = DEFAULT_TAB;

	// Dynamically-loaded tab component + a per-tab load error flag so we can
	// fail open (render a placeholder) instead of crashing the page if a
	// dynamic import ever fails (e.g. a chunk fails to load offline).
	let TabComponent: any = null;
	let loadError = false;
	let loadingTab: ProjectTab | null = null;

	// Confirms the marker text matches the contract constant verbatim; also
	// keeps the import "used" for lint/type-check purposes.
	console.assert(
		HOOK_BRAIN_TAB_MARKER === '<!-- P5-hook: brain-tab -->',
		'ProjectTabs: HOOK_BRAIN_TAB_MARKER drifted from contract.ts'
	);

	const TAB_LABELS: Record<ProjectTab, string> = {
		overview: 'Overview',
		files: 'Files',
		brain: 'Brain',
		settings: 'Settings',
		chat: 'Chat'
	};

	$: ext = getFolderDataExtensions(folder);

	function readHash() {
		activeTab = getActiveTabFromHash(typeof window !== 'undefined' ? window.location.hash : '');
	}

	function selectTab(tab: ProjectTab) {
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

	async function loadTab(tab: ProjectTab) {
		loadingTab = tab;
		loadError = false;
		TabComponent = null;

		try {
			let mod;
			switch (tab) {
				case 'overview':
					mod = await import('$lib/components/folders/tabs/OverviewTab.svelte');
					break;
				case 'files':
					mod = await import('$lib/components/folders/tabs/FilesTab.svelte');
					break;
				case 'settings':
					mod = await import('$lib/components/folders/tabs/SettingsTab.svelte');
					break;
				case 'chat':
					mod = await import('$lib/components/folders/tabs/ChatTab.svelte');
					break;
				case 'brain':
					// P5-hook: brain-tab — integrated (Wave B: BrainTab.svelte)
					mod = await import('$lib/components/folders/tabs/BrainTab.svelte');
					break;
				default:
					mod = await import('$lib/components/folders/tabs/OverviewTab.svelte');
			}

			if (loadingTab !== tab) return; // stale load, a newer tab switch won

			TabComponent = mod?.default ?? null;
		} catch (e) {
			console.error(`ProjectTabs: failed to load tab "${tab}"`, e);
			if (loadingTab === tab) {
				loadError = true;
				TabComponent = null;
			}
		}
	}

	$: if (activeTab) {
		loadTab(activeTab);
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
	<!-- Scrollable region: header + tab bar + tab content all scroll together
	     inside this container; tab bar becomes sticky on scroll. -->
	<div class="flex-1 overflow-auto">
		<!-- Project header -->
		<div data-dh-project-header class="max-w-6xl mx-auto px-6 md:px-8 pt-8 pb-4">
			<div class="flex items-start gap-4">
				<!-- Project icon (purple gradient tile) -->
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
						<p class="mt-1 text-sm opacity-40">No description yet — add one in Settings.</p>
					{/if}
				</div>
			</div>
		</div>

		<!-- Sticky tab bar (below header, above content) -->
		<div
			data-dh-tab-bar
			class="sticky top-0 z-20 bg-white/95 dark:bg-gray-900/95 backdrop-blur border-b border-gray-100 dark:border-gray-850"
		>
			<div class="max-w-6xl mx-auto px-6 md:px-8">
				<div class="flex items-center gap-1">
					{#each PROJECT_TABS as tab}
						<button
							type="button"
							data-dh-tab={tab}
							data-dh-active={activeTab === tab ? 'true' : 'false'}
							class="px-4 py-3 text-sm font-medium transition-colors {activeTab === tab
								? 'text-gray-900 dark:text-white'
								: 'text-gray-500 dark:text-gray-400 hover:text-gray-800 dark:hover:text-gray-200'}"
							on:click={() => selectTab(tab)}
						>
							{TAB_LABELS[tab]}
						</button>
					{/each}
				</div>
			</div>
		</div>

		<!-- Tab content -->
		<div data-dh-tab-content>
			<!-- P5-hook: brain-tab — integrated (Wave B: BrainTab.svelte loaded above) -->
			{#if loadError}
				<div class="max-w-6xl mx-auto px-6 md:px-8 py-8 opacity-60">
					Couldn't load this tab. Try switching tabs or reloading the page.
				</div>
			{:else if TabComponent}
				<svelte:component this={TabComponent} {folder} />
			{:else}
				<div class="max-w-6xl mx-auto px-6 md:px-8 py-8 opacity-60">Loading…</div>
			{/if}
		</div>
	</div>
</div>
