<!--
  DarkHorse fork · Wave A (P4-core)

  Project (folder) page tab shell. Renders a sticky tab bar for the five
  project tabs and dynamically imports whichever tab component is active.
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
	import { getActiveTabFromHash, setActiveTabHash } from '$lib/apis/folders/darkhorse';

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

<div data-dh-project-page class="w-full h-full flex flex-col">
	<div
		data-dh-tab-bar
		class="sticky top-0 z-10 flex items-center gap-1 px-4 py-2 border-b border-gray-100 dark:border-gray-850 bg-white dark:bg-gray-900"
	>
		{#each PROJECT_TABS as tab}
			<button
				type="button"
				data-dh-tab={tab}
				data-dh-active={activeTab === tab ? 'true' : 'false'}
				class="px-3 py-1.5 rounded-lg text-sm font-medium transition-colors {activeTab === tab
					? 'bg-gray-100 dark:bg-gray-800 text-gray-900 dark:text-white'
					: 'text-gray-500 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-850'}"
				on:click={() => selectTab(tab)}
			>
				{TAB_LABELS[tab]}
			</button>
		{/each}
	</div>

	<div class="flex-1 overflow-auto">
		<!-- P5-hook: brain-tab — integrated (Wave B: BrainTab.svelte loaded above) -->
		{#if loadError}
			<div class="p-6 opacity-60">
				Couldn't load this tab. Try switching tabs or reloading the page.
			</div>
		{:else if TabComponent}
			<svelte:component this={TabComponent} {folder} />
		{:else}
			<div class="p-6 opacity-60">Loading…</div>
		{/if}
	</div>
</div>
