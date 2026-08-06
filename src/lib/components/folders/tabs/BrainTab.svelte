<!--
  DarkHorse fork · P5 (Wave B) — Brain tab

  Read-only view (wave 1) of mem0 memories tagged for the current folder.
  Fetched via listFolderMemories() (darkhorse-p5.ts), which itself fails
  open to an empty array on any backend error — so this component never
  needs to render a distinct "error" UI; the empty state covers both
  "no memories yet" and "couldn't load memories" cases.

  Props: { folder: Folder }

  P6c: Creating a Brain now creates and persists a project knowledge collection.
-->
<!-- P5-hook: brain-tab -->
<script lang="ts">
	import { onMount } from 'svelte';
	import dayjs from 'dayjs';
	import { toast } from 'svelte-sonner';

	import { setFolderDataExtensions } from '$lib/apis/folders/darkhorse';
	import { createNewKnowledge } from '$lib/apis/knowledge';
	import type { BrainMemoryRow } from '$lib/components/folders/contract';

	// Minimal shape — this wave only needs `id` off the folder object.
	export let folder: { id: string; [key: string]: any };

	// P8: read-side mem0 integration is not wired yet. Prior versions POSTed to
	// `/api/v1/functions/list_folder_memories/run`, but OWUI has no such endpoint
	// (functions are chat-pipeline filters, not HTTP endpoints), so every Brain
	// tab load produced 405 log noise. We keep memories = [] and show an honest
	// empty state until per-folder mem0 tagging + a real query path land.
	let memories: BrainMemoryRow[] = [];
	let loading = false;
	let brainDailyUpdate = false;
	let savingBrainDailyUpdate = false;
	let creatingBrain = false;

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
		// P8: no fetch. Wiring folder-scoped memory reads requires the mem0 filter
		// to tag writes with folder_id AND a dedicated backend endpoint to query
		// them; both land in a later wave. Keep the empty list and skip the
		// 405-generating call.
		memories = [];
		loading = false;
	};

	const toggleBrainDailyUpdate = async () => {
		if (savingBrainDailyUpdate) return;

		const next = !brainDailyUpdate;
		brainDailyUpdate = next;
		savingBrainDailyUpdate = true;

		try {
			const updated = await setFolderDataExtensions(localStorage.token, folder, {
				brain_daily_update: next
			} as any);

			if (!updated) throw new Error('Folder preference update returned no folder');
			folder = updated;
		} catch (e) {
			console.error('BrainTab: failed to persist daily Brain preference', e);
			brainDailyUpdate = !next;
			toast.error('Could not save preference');
		} finally {
			savingBrainDailyUpdate = false;
		}
	};

	const createBrain = async () => {
		if (creatingBrain || folder?.data?.brain_collection_id) return;

		creatingBrain = true;
		try {
			const token = localStorage.token;
			const knowledge = await createNewKnowledge(
				token,
				folder.name + ' Brain',
				'Auto-created Brain collection for project memories',
				[]
			);
			if (!knowledge?.id) throw new Error('Brain collection creation returned no ID');

			const updated = await setFolderDataExtensions(token, folder, {
				brain_collection_id: knowledge.id
			} as any);
			if (!updated) throw new Error('Could not save the Brain collection link');

			folder = updated ?? folder;
			toast.success('Brain is live for this project');
		} catch (e) {
			console.error('BrainTab: failed to create Brain', e);
			toast.error('Could not create Brain');
		} finally {
			creatingBrain = false;
		}
	};

	onMount(() => {
		try {
			brainDailyUpdate = !!folder?.data?.brain_daily_update;
		} catch (e) {
			console.error('BrainTab: failed to hydrate daily Brain preference', e);
		}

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
	{:else if memories.length === 0 && folder?.data?.brain_collection_id}
		<div
			class="flex flex-1 flex-col items-center px-4 pt-[clamp(8rem,22vh,14rem)] pb-12 text-center"
		>
			<div
				class="w-full max-w-[520px] rounded-xl border border-gray-200 bg-white p-5 text-left dark:border-gray-800 dark:bg-gray-900"
			>
				<h2 class="text-lg font-medium text-gray-800 dark:text-white">Brain is live</h2>
				<p class="mt-1 text-sm leading-relaxed text-gray-500 dark:text-gray-400">
					The knowledge collection is created and linked to this project.
				</p>
				<p class="mt-3 text-xs leading-relaxed text-gray-500 dark:text-gray-500">
					Per-project memories are not surfaced here yet — the mem0 read path
					lands in a later wave. Documents you add in Files are already searchable
					by chats in this project.
				</p>
			</div>
		</div>
	{:else if memories.length === 0}
		<div
			class="flex flex-1 flex-col items-center px-4 pt-[clamp(8rem,22vh,14rem)] pb-12 text-center"
		>
			<div class="flex w-full max-w-[720px] flex-col items-center">
				<svg
					xmlns="http://www.w3.org/2000/svg"
					viewBox="0 0 40 40"
					fill="none"
					stroke="currentColor"
					stroke-width="2"
					stroke-linecap="round"
					stroke-linejoin="round"
					class="mb-3 size-10 text-gray-700 dark:text-gray-200"
					aria-hidden="true"
				>
					<circle cx="20" cy="20" r="15" />
					<path d="M14 18c0-3 2.2-5 5-5 2 0 3.5 1 4.5 2.5" />
					<path d="M26 22c0 3-2.2 5-5 5-2 0-3.5-1-4.5-2.5" />
					<path d="M17 20c1.1-1.5 2.2-2.2 3.5-2.2 1.3 0 2.4.7 3.5 2.2" />
					<path d="M20 13v14" />
				</svg>

				<h2 class="text-lg font-medium text-gray-800 dark:text-white">
					Brain makes this project smarter
				</h2>
				<p class="mt-1 max-w-[640px] text-sm text-gray-500 dark:text-gray-400">
					Organise activity from this project into a knowledge base that helps Computer work more
					effectively.
				</p>

				<div
					class="mt-4 w-full rounded-xl border border-gray-200 bg-white p-5 text-left dark:border-gray-800 dark:bg-gray-900"
				>
					<div class="flex flex-col gap-4 pb-5 sm:flex-row sm:items-center sm:justify-between">
						<div class="min-w-0">
							<div class="text-sm font-medium text-gray-800 dark:text-white">Update Brain daily</div>
							<p class="mt-1 text-xs leading-relaxed text-gray-500 dark:text-gray-400">
								Creates Brain on the next daily run, then updates it daily when there are new Computer
								sessions. Uses credits when it runs.
							</p>
						</div>
						<button
							type="button"
							role="switch"
							aria-checked={brainDailyUpdate}
							aria-label="Update Brain daily"
							disabled={savingBrainDailyUpdate}
							on:click={toggleBrainDailyUpdate}
							class="relative inline-flex h-5 w-8 shrink-0 rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-gray-400 focus:ring-offset-2 dark:focus:ring-offset-gray-900 disabled:cursor-not-allowed disabled:opacity-50 {brainDailyUpdate
								? 'bg-gray-800 dark:bg-gray-100'
								: 'bg-gray-300 dark:bg-gray-700'}"
						>
							<span
								class="pointer-events-none inline-block size-4 translate-y-0.5 rounded-full bg-white shadow-sm transition-transform {brainDailyUpdate
									? 'translate-x-3.5 dark:bg-gray-900'
									: 'translate-x-0.5'}"
							></span>
						</button>
					</div>

					<div class="border-t border-gray-200 pt-5 dark:border-gray-800">
						<div class="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
							<div class="min-w-0">
								<div class="text-sm font-medium text-gray-800 dark:text-white">Create Brain now</div>
								<p class="mt-1 text-xs leading-relaxed text-gray-500 dark:text-gray-400">
									Creates Brain immediately from current Computer sessions. Runs once and uses credits.
								</p>
							</div>
							<button
								type="button"
								on:click={createBrain}
								disabled={creatingBrain}
								class="shrink-0 rounded-lg px-3 py-1.5 text-sm font-medium text-white transition-colors hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-gray-400 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 dark:focus:ring-offset-gray-900"
								style="background: var(--dh-accent-strong);"
							>
								{creatingBrain ? 'Creating Brain…' : 'Create Brain'}
							</button>
						</div>
					</div>
				</div>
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
