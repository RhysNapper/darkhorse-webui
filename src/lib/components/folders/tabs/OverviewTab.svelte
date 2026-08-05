<!--
  DarkHorse fork · Wave A (P4-core)

  Overview tab: folder name, editable description, quick stats, and a
  summary block. The summary block is a P5 (Wave B) integration point —
  we render the hook marker plus a placeholder until the summarizer lands.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';

	import { getSharedFolderChats } from '$lib/apis/folders';
	import { getFolderDataExtensions, setFolderDataExtensions } from '$lib/apis/folders/darkhorse';
	import { generateOverviewSummary } from '$lib/apis/folders/darkhorse-p5';
	import { HOOK_SUMMARY_MARKER } from '$lib/components/folders/contract';

	export let folder: any;

	let description = '';
	let editingDescription = false;
	let savingDescription = false;

	let chatCount: number | null = null;
	let fileCount = 0;
	let statsError = false;

	// Wave B integration: overview summary generator (fail-open on any error).
	let regeneratingSummary = false;
	async function regenerateSummary() {
		if (regeneratingSummary) return;
		regeneratingSummary = true;
		try {
			const text = await generateOverviewSummary(folder.id, { force: true });
			if (text) {
				// Refresh local view via folder mutation — mirrors Wave A's setFolderDataExtensions path.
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

	// Confirms the marker text matches the contract constant verbatim; also
	// keeps the import "used" for lint/type-check purposes.
	console.assert(
		HOOK_SUMMARY_MARKER === '<!-- P5-hook: summary -->',
		'OverviewTab: HOOK_SUMMARY_MARKER drifted from contract.ts'
	);

	$: ext = getFolderDataExtensions(folder);
	$: description = ext.description ?? '';
	$: fileCount = ext.knowledge_id ? fileCount : 0;

	async function loadStats() {
		statsError = false;
		try {
			const res = await getSharedFolderChats(localStorage.token, folder.id, {}).catch(() => null);
			chatCount = Array.isArray(res) ? res.length : (res?.total ?? res?.chats?.length ?? 0);
		} catch (e) {
			console.error('OverviewTab: failed to load chat stats', e);
			statsError = true;
			chatCount = null;
		}
	}

	async function saveDescription() {
		savingDescription = true;
		try {
			const updated = await setFolderDataExtensions(localStorage.token, folder, { description });
			if (!updated) {
				throw new Error('Update failed');
			}
			folder = updated;
			toast.success('Description saved');
			editingDescription = false;
		} catch (e) {
			console.error('OverviewTab: failed to save description', e);
			toast.error('Could not save description');
		} finally {
			savingDescription = false;
		}
	}

	onMount(() => {
		loadStats();
	});
</script>

<div class="max-w-3xl mx-auto px-6 py-8 flex flex-col gap-8">
	<div>
		<h1 class="text-2xl font-semibold text-gray-900 dark:text-white">
			{folder?.name ?? 'Project'}
		</h1>
	</div>

	<div>
		<h2 class="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Description</h2>
		{#if editingDescription}
			<textarea
				class="w-full rounded-lg border border-gray-200 dark:border-gray-800 bg-transparent p-3 text-sm resize-y min-h-[80px]"
				bind:value={description}
				disabled={savingDescription}
			></textarea>
			<div class="flex gap-2 mt-2">
				<button
					type="button"
					class="px-3 py-1.5 text-sm rounded-lg bg-gray-900 text-white dark:bg-white dark:text-gray-900 disabled:opacity-50"
					disabled={savingDescription}
					on:click={saveDescription}
				>
					Save
				</button>
				<button
					type="button"
					class="px-3 py-1.5 text-sm rounded-lg text-gray-500 hover:bg-gray-50 dark:hover:bg-gray-850"
					disabled={savingDescription}
					on:click={() => {
						editingDescription = false;
						description = ext.description ?? '';
					}}
				>
					Cancel
				</button>
			</div>
		{:else}
			<button
				type="button"
				class="w-full text-left text-sm rounded-lg p-3 -m-3 hover:bg-gray-50 dark:hover:bg-gray-850"
				on:click={() => (editingDescription = true)}
			>
				{#if description}
					<span class="text-gray-700 dark:text-gray-300">{description}</span>
				{:else}
					<span class="opacity-60">No description</span>
				{/if}
			</button>
		{/if}
	</div>

	<div class="flex gap-6 text-sm">
		<div>
			<div class="text-gray-500 dark:text-gray-400">Chats</div>
			<div class="text-lg font-medium">
				{#if statsError}
					—
				{:else if chatCount === null}
					…
				{:else}
					{chatCount}
				{/if}
			</div>
		</div>
		<div>
			<div class="text-gray-500 dark:text-gray-400">Files</div>
			<div class="text-lg font-medium">{fileCount}</div>
		</div>
		<div>
			<div class="text-gray-500 dark:text-gray-400">Last updated</div>
			<div class="text-lg font-medium">
				{folder?.updated_at
					? new Date(folder.updated_at * 1000 || folder.updated_at).toLocaleString()
					: '—'}
			</div>
		</div>
	</div>

	<div>
		<div class="flex items-center justify-between mb-2">
			<h2 class="text-sm font-medium text-gray-500 dark:text-gray-400">Summary</h2>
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
			<div class="text-sm text-gray-700 dark:text-gray-300 whitespace-pre-wrap">
				{ext.overview_summary}
			</div>
			{#if ext.overview_summary_generated_at}
				<div class="text-xs opacity-40 mt-1">
					Generated {new Date(ext.overview_summary_generated_at).toLocaleString()}
				</div>
			{/if}
		{:else}
			<div class="opacity-60 text-sm">No summary yet. Click Generate to create one.</div>
		{/if}
	</div>
</div>
