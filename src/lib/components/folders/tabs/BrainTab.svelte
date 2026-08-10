<!-- P5-hook: brain-tab -->
<script lang="ts">
	import { onMount } from 'svelte';
	import dayjs from 'dayjs';
	import relativeTime from 'dayjs/plugin/relativeTime';
	import { toast } from 'svelte-sonner';

	import {
		getFolderBrainMemories,
		untagFolderBrainMemory,
		type BrainCategory,
		type BrainMemory
	} from '$lib/apis/folders/darkhorse-brain';
	import ConfirmDialog from '$lib/components/common/ConfirmDialog.svelte';
	import Modal from '$lib/components/common/Modal.svelte';
	import Tooltip from '$lib/components/common/Tooltip.svelte';
	import ChevronDown from '$lib/components/icons/ChevronDown.svelte';
	import Document from '$lib/components/icons/Document.svelte';
	import GlobeAlt from '$lib/components/icons/GlobeAlt.svelte';
	import Grid from '$lib/components/icons/Grid.svelte';
	import ListBullet from '$lib/components/icons/ListBullet.svelte';
	import XMark from '$lib/components/icons/XMark.svelte';

	dayjs.extend(relativeTime);

	export let folder: { id: string; name?: string; [key: string]: any };

	type TreeCategory = BrainCategory | 'all';
	type ViewMode = 'grid' | 'list';

	const categories: { key: BrainCategory; label: string }[] = [
		{ key: 'concept', label: 'Concepts' },
		{ key: 'entity', label: 'Entities' },
		{ key: 'workstream', label: 'Workstreams' }
	];

	let mounted = false;
	let activeFolderId = '';
	let requestId = 0;
	let loading = true;
	let degraded = false;
	let totalMemories = 0;
	let allMemories: BrainMemory[] = [];
	let categoryMemories: BrainMemory[] = [];
	let selectedCategory: TreeCategory = 'all';
	let viewMode: ViewMode = 'grid';
	let expandedCategories: Record<BrainCategory, boolean> = {
		concept: true,
		entity: true,
		workstream: true
	};
	let selectedMemory: BrainMemory | null = null;
	let showMemoryModal = false;
	let memoryPendingRemoval: BrainMemory | null = null;
	let showRemoveConfirm = false;
	let removingMemory = false;

	// These two must be reactive declarations, not plain functions called from
	// markup. As functions, Svelte only tracked the argument passed in the
	// template expression -- `allMemories` was read inside the function body, so
	// it was never a dependency. The left rail computed its counts once against
	// the initial empty array and rendered 0 forever, while the grid only appeared
	// to work because its enclosing {:else if} chain reads `currentMemories` and
	// so re-rendered incidentally when memories loaded. Same bug, one symptom.
	$: categoryCounts = allMemories.reduce<Record<string, number>>((counts, memory) => {
		counts[memory.category] = (counts[memory.category] ?? 0) + 1;
		return counts;
	}, {});

	$: memoriesByCategory = allMemories.reduce<Record<string, BrainMemory[]>>((groups, memory) => {
		(groups[memory.category] ??= []).push(memory);
		return groups;
	}, {});

	$: currentMemories = selectedCategory === 'all' ? allMemories : categoryMemories;
	$: projectName = folder?.name?.trim() || 'this Project';

	$: if (mounted && folder?.id && folder.id !== activeFolderId) {
		activeFolderId = folder.id;
		selectedCategory = 'all';
		viewMode = 'grid';
		allMemories = [];
		categoryMemories = [];
		totalMemories = 0;
		selectedMemory = null;
		showMemoryModal = false;
		loadMemories('all');
	}

	onMount(() => {
		mounted = true;
	});

	function categoryLabel(category: BrainCategory): string {
		return categories.find((item) => item.key === category)?.label ?? category;
	}

	function memoryTitle(memory: BrainMemory): string {
		const firstLine = (memory?.text ?? '')
			.split('\n')
			.map((line) => line.trim())
			.find(Boolean);
		return firstLine || 'Untitled memory';
	}

	function memoryPreview(memory: BrainMemory): string {
		return (memory?.text ?? '').replace(/\s+/g, ' ').trim() || 'No preview available';
	}

	function relativeDate(value?: string): string {
		if (!value || !dayjs(value).isValid()) return '';
		return dayjs(value).fromNow();
	}

	function fullDate(value?: string): string {
		if (!value || !dayjs(value).isValid()) return '—';
		return dayjs(value).format('MMM D, YYYY h:mm A');
	}

	async function loadMemories(category: TreeCategory = selectedCategory) {
		const folderId = folder?.id;
		if (!folderId || typeof localStorage === 'undefined') return;

		const thisRequest = ++requestId;
		loading = true;
		degraded = false;

		try {
			const response = await getFolderBrainMemories(localStorage.token, folderId, {
				category: category === 'all' ? undefined : category,
				page: 1,
				pageSize: 200
			});
			if (thisRequest !== requestId) return;

			if (category === 'all') {
				allMemories = response.items;
				totalMemories = response.total;
			} else {
				categoryMemories = response.items;
			}
			degraded = response.degraded;
		} catch (error) {
			if (thisRequest !== requestId) return;

			console.error('BrainTab: failed to load Brain memories', error);
			degraded = true;
			if (category === 'all') {
				allMemories = [];
				totalMemories = 0;
			} else {
				categoryMemories = [];
			}
		} finally {
			if (thisRequest === requestId) loading = false;
		}
	}

	function selectCategory(category: TreeCategory) {
		if (selectedCategory === category && !loading) return;

		selectedCategory = category;
		if (category !== 'all') categoryMemories = [];
		loadMemories(category);
	}

	function toggleCategory(category: BrainCategory) {
		expandedCategories = {
			...expandedCategories,
			[category]: !expandedCategories[category]
		};
	}

	function openMemory(memory: BrainMemory) {
		selectedMemory = memory;
		showMemoryModal = true;
	}

	function requestRemoveMemory(memory: BrainMemory | null) {
		if (!memory?.id || removingMemory) return;
		memoryPendingRemoval = memory;
		showRemoveConfirm = true;
	}

	async function removePendingMemory() {
		const memory = memoryPendingRemoval;
		if (!memory?.id || !folder?.id || removingMemory) return;

		removingMemory = true;
		try {
			const response = await untagFolderBrainMemory(localStorage.token, folder.id, memory.id);
			if (!response?.ok && !response?.not_found) {
				throw new Error('Brain memory could not be removed');
			}

			allMemories = allMemories.filter((item) => item.id !== memory.id);
			categoryMemories = categoryMemories.filter((item) => item.id !== memory.id);
			totalMemories = Math.max(0, totalMemories - 1);
			showMemoryModal = false;
			selectedMemory = null;
			memoryPendingRemoval = null;
			toast.success("Removed from this Project's Brain");

			await loadMemories('all');
			if (selectedCategory !== 'all') await loadMemories(selectedCategory);
		} catch (error) {
			console.error('BrainTab: failed to remove Brain memory', error);
			toast.error('Could not remove this memory from the Brain');
		} finally {
			removingMemory = false;
		}
	}
</script>

<ConfirmDialog
	bind:show={showRemoveConfirm}
	title="Remove from Brain?"
	confirmLabel="Remove"
	on:confirm={removePendingMemory}
	on:cancel={() => {
		memoryPendingRemoval = null;
	}}
>
	<div class="flex-1 text-sm leading-relaxed text-gray-500 dark:text-gray-400">
		Remove this from the <span class="font-medium text-gray-700 dark:text-gray-200"
			>{projectName}</span
		>
		Brain? The memory stays in your Global Memory and other chats can still recall it. Only the Brain
		page for this Project is removed.
	</div>
</ConfirmDialog>

<Modal
	bind:show={showMemoryModal}
	size="md"
	containerClassName="p-3"
	className="bg-white dark:bg-gray-900 rounded-3xl"
>
	{#if selectedMemory}
		<div class="w-full p-5 dark:text-gray-300">
			<div
				class="flex items-start justify-between gap-4 border-b border-gray-100 pb-4 dark:border-gray-850"
			>
				<div class="min-w-0">
					<h2 class="line-clamp-2 text-lg font-medium text-gray-900 dark:text-white">
						{memoryTitle(selectedMemory)}
					</h2>
					<span
						class="mt-2 inline-flex rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-600 dark:bg-gray-800 dark:text-gray-300"
					>
						{categoryLabel(selectedMemory.category)}
					</span>
				</div>
				<button
					type="button"
					aria-label="Close memory details"
					class="shrink-0 rounded-lg p-1.5 text-gray-500 transition-colors hover:bg-gray-100 hover:text-gray-900 dark:text-gray-400 dark:hover:bg-gray-800 dark:hover:text-gray-100"
					on:click={() => (showMemoryModal = false)}
				>
					<XMark className="size-4" />
				</button>
			</div>

			<div
				class="max-h-[48vh] overflow-y-auto py-4 text-sm leading-relaxed text-gray-700 dark:text-gray-200"
			>
				<div class="whitespace-pre-wrap break-words">{selectedMemory.text}</div>
			</div>

			<div
				class="flex flex-col gap-4 border-t border-gray-100 pt-4 dark:border-gray-850 sm:flex-row sm:items-end sm:justify-between"
			>
				<div class="grid gap-1 text-xs text-gray-500 dark:text-gray-400">
					<div>Created {fullDate(selectedMemory.created_at)}</div>
					<div>Updated {fullDate(selectedMemory.updated_at)}</div>
				</div>
				<button
					type="button"
					disabled={removingMemory}
					class="shrink-0 rounded-lg border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 transition-colors hover:bg-gray-100 disabled:cursor-not-allowed disabled:opacity-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
					on:click={() => requestRemoveMemory(selectedMemory)}
				>
					Remove from Brain
				</button>
			</div>
		</div>
	{/if}
</Modal>

<div class="mx-auto max-w-6xl px-6 py-8">
	<div
		class="mb-6 rounded-xl border border-gray-200 bg-white p-5 dark:border-gray-800 dark:bg-gray-900"
	>
		<h2 class="text-lg font-medium text-gray-900 dark:text-white">Brain</h2>
		<p class="mt-1 max-w-2xl text-sm leading-relaxed text-gray-500 dark:text-gray-400">
			Organised memory based on your sessions and connectors, used by Computer
		</p>
	</div>

	<div class="grid grid-cols-[260px_minmax(0,1fr)] gap-8 max-[900px]:grid-cols-1">
		<aside class="min-w-0 max-[900px]:hidden" aria-label="Brain page tree">
			<div
				class="flex min-h-[420px] flex-col rounded-xl border border-gray-200 bg-white p-2 dark:border-gray-800 dark:bg-gray-900"
			>
				<button
					type="button"
					class={`flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left text-sm transition-colors ${
						selectedCategory === 'all'
							? 'bg-gray-100 font-medium text-gray-900 dark:bg-gray-800 dark:text-white'
							: 'text-gray-600 hover:bg-gray-50 dark:text-gray-300 dark:hover:bg-gray-800'
					}`}
					on:click={() => selectCategory('all')}
				>
					<Document className="size-4 shrink-0 text-gray-500 dark:text-gray-400" />
					<span class="min-w-0 flex-1">All</span>
					<span class="shrink-0 text-xs text-gray-500 dark:text-gray-400"
						>{totalMemories} pages</span
					>
				</button>

				<div class="mt-2 border-t border-gray-100 pt-2 dark:border-gray-850">
					{#each categories as category}
						<div class="mb-1">
							<div
								class={`flex items-center rounded-lg transition-colors ${
									selectedCategory === category.key
										? 'bg-gray-100 dark:bg-gray-800'
										: 'hover:bg-gray-50 dark:hover:bg-gray-800'
								}`}
							>
								<button
									type="button"
									class={`flex min-w-0 flex-1 items-center gap-2 rounded-l-lg px-2 py-2 text-left text-sm ${
										selectedCategory === category.key
											? 'font-medium text-gray-900 dark:text-white'
											: 'text-gray-600 dark:text-gray-300'
									}`}
									on:click={() => selectCategory(category.key)}
								>
									<Document className="size-4 shrink-0 text-gray-500 dark:text-gray-400" />
									<span class="min-w-0 flex-1">{category.label}</span>
									<span class="shrink-0 text-xs text-gray-500 dark:text-gray-400">
										{categoryCounts[category.key] ?? 0}
									</span>
								</button>
								<button
									type="button"
									class="rounded-r-lg p-2 text-gray-500 transition-colors hover:text-gray-900 dark:text-gray-400 dark:hover:text-gray-100"
									aria-label={`${expandedCategories[category.key] ? 'Collapse' : 'Expand'} ${category.label}`}
									aria-expanded={expandedCategories[category.key]}
									on:click={() => toggleCategory(category.key)}
								>
									<ChevronDown
										className={`size-3.5 transition-transform ${expandedCategories[category.key] ? '' : '-rotate-90'}`}
									/>
								</button>
							</div>

							{#if expandedCategories[category.key]}
								<div
									class="ml-6 mt-1 space-y-0.5 border-l border-gray-100 pl-2 dark:border-gray-850"
								>
									{#each (memoriesByCategory[category.key] ?? []).slice(0, 6) as memory (memory.id)}
										<button
											type="button"
											class="block w-full truncate rounded-md px-2 py-1.5 text-left text-xs text-gray-500 transition-colors hover:bg-gray-100 hover:text-gray-900 dark:text-gray-400 dark:hover:bg-gray-800 dark:hover:text-gray-100"
											title={memoryTitle(memory)}
											on:click={() => openMemory(memory)}
										>
											{memoryTitle(memory)}
										</button>
									{/each}
									{#if (categoryCounts[category.key] ?? 0) > 6}
										<div class="px-2 py-1 text-xs text-gray-400 dark:text-gray-500">
											{(categoryCounts[category.key] ?? 0) - 6} more pages
										</div>
									{/if}
								</div>
							{/if}
						</div>
					{/each}
				</div>

				<div class="mt-auto border-t border-gray-100 pt-2 dark:border-gray-850">
					<Tooltip content="Coming soon" className="block">
						<span class="block">
							<button
								type="button"
								disabled
								class="flex w-full cursor-not-allowed items-center gap-2 rounded-lg px-2 py-2 text-left text-sm text-gray-400 opacity-60 dark:text-gray-500"
							>
								<GlobeAlt className="size-4 shrink-0" />
								<span>Globe view</span>
							</button>
						</span>
					</Tooltip>
				</div>
			</div>
		</aside>

		<main class="min-w-0">
			<div class="mb-5 flex items-start justify-between gap-4">
				<div>
					<h3 class="text-lg font-medium text-gray-900 dark:text-white">
						{selectedCategory === 'all' ? 'All pages' : categoryLabel(selectedCategory)}
					</h3>
					<p class="mt-0.5 text-xs text-gray-500 dark:text-gray-400">
						{selectedCategory === 'all' ? totalMemories : currentMemories.length} page{(selectedCategory ===
						'all'
							? totalMemories
							: currentMemories.length) === 1
							? ''
							: 's'}
					</p>
				</div>
				<div class="flex shrink-0 items-center gap-1">
					{#if selectedCategory === 'all'}
						<button
							type="button"
							aria-label="Use card view"
							aria-pressed={viewMode === 'grid'}
							class={`rounded-lg p-2 transition-colors ${
								viewMode === 'grid'
									? 'bg-gray-100 text-gray-900 dark:bg-gray-800 dark:text-white'
									: 'text-gray-500 hover:bg-gray-100 hover:text-gray-900 dark:text-gray-400 dark:hover:bg-gray-800 dark:hover:text-gray-100'
							}`}
							on:click={() => (viewMode = 'grid')}
						>
							<Grid className="size-4" />
						</button>
						<button
							type="button"
							aria-label="Use list view"
							aria-pressed={viewMode === 'list'}
							class={`rounded-lg p-2 transition-colors ${
								viewMode === 'list'
									? 'bg-gray-100 text-gray-900 dark:bg-gray-800 dark:text-white'
									: 'text-gray-500 hover:bg-gray-100 hover:text-gray-900 dark:text-gray-400 dark:hover:bg-gray-800 dark:hover:text-gray-100'
							}`}
							on:click={() => (viewMode = 'list')}
						>
							<ListBullet className="size-4" />
						</button>
					{/if}
					<Tooltip content="Coming soon" className="block">
						<span class="block">
							<button
								type="button"
								disabled
								aria-label="Globe view coming soon"
								class="cursor-not-allowed rounded-lg p-2 text-gray-400 opacity-60 dark:text-gray-500"
							>
								<GlobeAlt className="size-4" />
							</button>
						</span>
					</Tooltip>
				</div>
			</div>

			{#if degraded}
				<div
					class="mb-4 rounded-xl border border-gray-200 bg-gray-50 px-3 py-2.5 text-sm text-gray-600 dark:border-gray-800 dark:bg-gray-900 dark:text-gray-300"
					role="status"
				>
					Brain data is temporarily unavailable. Chat still works.
				</div>
			{/if}

			{#if loading}
				<div
					class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3"
					aria-label="Loading Brain pages"
				>
					{#each Array(6) as _}
						<div
							class="h-40 animate-pulse rounded-xl border border-gray-100 bg-gray-50 p-4 dark:border-gray-850 dark:bg-gray-900"
						>
							<div class="h-3 w-16 rounded bg-gray-200 dark:bg-gray-800"></div>
							<div class="mt-4 h-4 w-4/5 rounded bg-gray-200 dark:bg-gray-800"></div>
							<div class="mt-2 h-3 w-full rounded bg-gray-200 dark:bg-gray-800"></div>
							<div class="mt-2 h-3 w-3/4 rounded bg-gray-200 dark:bg-gray-800"></div>
						</div>
					{/each}
				</div>
			{:else if totalMemories === 0 && !degraded}
				<div
					class="flex min-h-[280px] items-center justify-center px-6 text-center text-sm leading-relaxed text-gray-500 dark:text-gray-400"
				>
					This Project's Brain is empty. Chat in this Project to build it up.
				</div>
			{:else if selectedCategory !== 'all' && currentMemories.length === 0}
				<div
					class="flex min-h-[240px] items-center justify-center text-sm text-gray-500 dark:text-gray-400"
				>
					No pages
				</div>
			{:else if selectedCategory === 'all' && currentMemories.length === 0}
				<div
					class="flex min-h-[240px] items-center justify-center text-sm text-gray-500 dark:text-gray-400"
				>
					No pages
				</div>
			{:else if selectedCategory === 'all' && viewMode === 'grid'}
				<div class="space-y-7">
					{#each categories as category}
						{@const memories = memoriesByCategory[category.key] ?? []}
						{#if memories.length > 0}
							<section aria-label={category.label}>
								<div class="mb-3 flex items-center justify-between">
									<h4 class="text-sm font-medium text-gray-700 dark:text-gray-200">
										{category.label}
									</h4>
									<span class="text-xs text-gray-500 dark:text-gray-400"
										>{memories.length} pages</span
									>
								</div>
								<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
									{#each memories as memory (memory.id)}
										<button
											type="button"
											class="flex min-h-40 flex-col rounded-xl border border-gray-200 bg-white p-4 text-left transition-colors hover:border-gray-300 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-gray-400 dark:border-gray-800 dark:bg-gray-900 dark:hover:border-gray-700 dark:hover:bg-gray-850"
											on:click={() => openMemory(memory)}
										>
											<div class="flex items-start justify-between gap-3">
												<h5
													class="line-clamp-2 text-sm font-medium leading-snug text-gray-900 dark:text-gray-100"
												>
													{memoryTitle(memory)}
												</h5>
												<span class="shrink-0 text-xs text-gray-500 dark:text-gray-400">
													{relativeDate(memory.updated_at ?? memory.created_at)}
												</span>
											</div>
											<p
												class="mt-3 line-clamp-3 text-xs leading-relaxed text-gray-500 dark:text-gray-400"
											>
												{memoryPreview(memory)}
											</p>
										</button>
									{/each}
								</div>
							</section>
						{/if}
					{/each}
				</div>
			{:else}
				<div class="border-t border-gray-100 dark:border-gray-850">
					{#each currentMemories as memory (memory.id)}
						<button
							type="button"
							class="flex min-h-16 w-full items-center gap-3 border-b border-gray-100 px-2 py-3 text-left transition-colors hover:bg-gray-50 dark:border-gray-850 dark:hover:bg-gray-900"
							on:click={() => openMemory(memory)}
						>
							<Document className="size-4 shrink-0 text-gray-500 dark:text-gray-400" />
							<div class="min-w-0 flex-1">
								<div class="flex min-w-0 items-center gap-2">
									<span class="truncate text-sm font-medium text-gray-900 dark:text-gray-100">
										{memoryTitle(memory)}
									</span>
									{#if selectedCategory === 'all'}
										<span
											class="shrink-0 rounded-full bg-gray-100 px-1.5 py-0.5 text-[11px] text-gray-500 dark:bg-gray-800 dark:text-gray-400"
										>
											{categoryLabel(memory.category)}
										</span>
									{/if}
								</div>
								<p class="mt-0.5 truncate text-xs text-gray-500 dark:text-gray-400">
									{memoryPreview(memory)}
								</p>
							</div>
							<span class="shrink-0 text-xs text-gray-500 dark:text-gray-400">
								{relativeDate(memory.updated_at ?? memory.created_at)}
							</span>
						</button>
					{/each}
				</div>
			{/if}
		</main>
	</div>
</div>
