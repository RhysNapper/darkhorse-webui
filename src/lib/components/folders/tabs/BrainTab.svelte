<!--
  DarkHorse fork · P5 (Wave B) — Brain tab

  Read-only view (wave 1) of mem0 memories tagged for the current folder.
  Fetched via listFolderMemories() (darkhorse-p5.ts), which itself fails
  open to an empty array on any backend error — so this component never
  needs to render a distinct "error" UI; the empty state covers both
  "no memories yet" and "couldn't load memories" cases.

  Props: { folder: Folder }
-->
<!-- P5-hook: brain-tab -->
<script lang="ts">
	import { onMount } from 'svelte';
	import dayjs from 'dayjs';

	import { listFolderMemories } from '$lib/apis/folders/darkhorse-p5';
	import type { BrainMemoryRow } from '$lib/components/folders/contract';

	// Minimal shape — this wave only needs `id` off the folder object.
	export let folder: { id: string; [key: string]: any };

	let memories: BrainMemoryRow[] = [];
	let loading = true;

	const formatDate = (value?: string): string => {
		if (!value) return '';
		try {
			const d = dayjs(value);
			return d.isValid() ? d.format('MMM D, YYYY h:mm A') : '';
		} catch {
			return '';
		}
	};

	const load = async () => {
		loading = true;
		try {
			memories = await listFolderMemories(folder?.id ?? '');
		} catch {
			// listFolderMemories already fails open, but guard defensively
			// in case a future refactor forgets to.
			memories = [];
		} finally {
			loading = false;
		}
	};

	onMount(() => {
		load();
	});

	$: if (folder?.id) {
		load();
	}
</script>

<div class="flex flex-col w-full h-full">
	{#if loading}
		<div class="flex items-center justify-center py-12 text-sm text-gray-500 dark:text-gray-400">
			Loading memories...
		</div>
	{:else if memories.length === 0}
		<div class="flex flex-col items-center justify-center py-12 px-4 text-center">
			<div class="text-sm text-gray-500 dark:text-gray-400 max-w-sm">
				No memories tagged for this project yet. Send a chat inside this project and one will be
				created.
			</div>
		</div>
	{:else}
		<div class="flex flex-col gap-2 py-2">
			{#each memories as row (row.id)}
				<div
					class="flex flex-col gap-1 px-4 py-3 rounded-xl border border-gray-100 dark:border-gray-850 bg-white dark:bg-gray-900"
				>
					<div class="text-sm text-gray-800 dark:text-gray-100 whitespace-pre-wrap break-words">
						{row.memory}
					</div>
					<div class="flex items-center gap-2 text-xs text-gray-400 dark:text-gray-500">
						{#if row.created_at}
							<span>{formatDate(row.created_at)}</span>
						{/if}
						{#if row.score !== undefined && row.score !== null}
							<span>&middot;</span>
							<span>score {row.score.toFixed ? row.score.toFixed(2) : row.score}</span>
						{/if}
					</div>
				</div>
			{/each}
		</div>
	{/if}
</div>
