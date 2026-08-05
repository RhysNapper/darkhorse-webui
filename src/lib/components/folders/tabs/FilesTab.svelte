<!--
  DarkHorse fork · Wave A (P4-core)

  Files tab: read-only listing of the knowledge collection linked to this
  project via `folder.data.knowledge_id`. If no collection is linked yet,
  shows an empty state. Fails open on any fetch error.
-->
<script lang="ts">
	import { onMount } from 'svelte';

	import { getKnowledgeById } from '$lib/apis/knowledge';
	import { getFolderDataExtensions } from '$lib/apis/folders/darkhorse';

	export let folder: any;

	$: ext = getFolderDataExtensions(folder);

	let loading = true;
	let loadError = false;
	let files: any[] = [];

	function formatSize(bytes: number | undefined): string {
		if (bytes === undefined || bytes === null || Number.isNaN(bytes)) return '—';
		if (bytes < 1024) return `${bytes} B`;
		const units = ['KB', 'MB', 'GB', 'TB'];
		let value = bytes;
		let i = -1;
		do {
			value /= 1024;
			i++;
		} while (value >= 1024 && i < units.length - 1);
		return `${value.toFixed(1)} ${units[i]}`;
	}

	function formatDate(ts: number | string | undefined): string {
		if (!ts) return '—';
		try {
			const ms = typeof ts === 'number' ? (ts > 1e12 ? ts : ts * 1000) : Date.parse(ts);
			return new Date(ms).toLocaleString();
		} catch {
			return '—';
		}
	}

	async function loadFiles() {
		loading = true;
		loadError = false;
		files = [];

		try {
			const knowledgeId = ext.knowledge_id;
			if (!knowledgeId) {
				return;
			}

			const knowledge = await getKnowledgeById(localStorage.token, knowledgeId);
			files = knowledge?.files ?? [];
		} catch (e) {
			console.error('FilesTab: failed to load knowledge files', e);
			loadError = true;
			files = [];
		} finally {
			loading = false;
		}
	}

	onMount(() => {
		loadFiles();
	});
</script>

<div class="max-w-3xl mx-auto px-6 py-8">
	{#if loading}
		<div class="opacity-60 text-sm">Loading files…</div>
	{:else if loadError}
		<div class="opacity-60 text-sm">
			Couldn't load files for this project. Please try again later.
		</div>
	{:else if !ext.knowledge_id}
		<div class="opacity-60 text-sm">
			This project is not yet linked to a knowledge collection.
		</div>
	{:else if files.length === 0}
		<div class="opacity-60 text-sm">This knowledge collection has no files yet.</div>
	{:else}
		<table class="w-full text-sm">
			<thead>
				<tr class="text-left text-gray-500 dark:text-gray-400 border-b border-gray-100 dark:border-gray-850">
					<th class="py-2 pr-4 font-medium">Filename</th>
					<th class="py-2 pr-4 font-medium">Size</th>
					<th class="py-2 pr-4 font-medium">Modified</th>
				</tr>
			</thead>
			<tbody>
				{#each files as file}
					<tr class="border-b border-gray-50 dark:border-gray-900">
						<td class="py-2 pr-4">{file?.meta?.name ?? file?.filename ?? file?.id ?? 'Untitled'}</td>
						<td class="py-2 pr-4">{formatSize(file?.meta?.size ?? file?.size)}</td>
						<td class="py-2 pr-4"
							>{formatDate(file?.updated_at ?? file?.meta?.updated_at ?? file?.created_at)}</td
						>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
</div>
