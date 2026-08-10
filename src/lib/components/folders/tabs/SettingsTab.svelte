<!--
  DarkHorse fork · Wave A (P4-core)

  Settings tab: edit name / description / system prompt, and delete the
  project (with a confirm modal). All saves fail open with a toast on
  error and never leave the form in a broken state.
-->
<script lang="ts">
	import { goto } from '$app/navigation';
	import { toast } from 'svelte-sonner';

	import ConfirmDialog from '$lib/components/common/ConfirmDialog.svelte';
	import { updateFolderById, deleteFolderById } from '$lib/apis/folders';
	import { getFolderDataExtensions, setFolderDataExtensions } from '$lib/apis/folders/darkhorse';
	import { selectedFolder } from '$lib/stores';

	export let folder: any;

	// P4e: plain const, NOT `$:` reactive. A reactive statement doesn't run
	// until after script init, so `ext` was undefined when the `let` lines
	// below executed → TypeError on mount → tab appeared "unclickable"
	// (Svelte aborted the DOM swap and the previous tab's content stayed).
	// The form intentionally snapshots values at mount — live folder updates
	// must not clobber in-progress edits.
	const ext = getFolderDataExtensions(folder);

	let name = folder?.name ?? '';
	let description = ext.description ?? '';
	let systemPrompt = ext.system_prompt ?? '';

	let savingName = false;
	let savingDescription = false;
	let savingSystemPrompt = false;
	let showDeleteConfirm = false;
	let deleting = false;
	let activeSection = 'context';

	async function saveName() {
		if (!name?.trim()) {
			toast.error('Name cannot be empty');
			return;
		}
		savingName = true;
		try {
			const updated = await updateFolderById(localStorage.token, folder.id, {
				name,
				data: folder?.data
			});
			if (!updated) throw new Error('Update failed');
			folder = updated;
			selectedFolder.set(updated);
			toast.success('Name saved');
		} catch (e) {
			console.error('SettingsTab: failed to save name', e);
			toast.error('Could not save name');
		} finally {
			savingName = false;
		}
	}

	async function saveDescription() {
		savingDescription = true;
		try {
			const updated = await setFolderDataExtensions(localStorage.token, folder, { description });
			if (!updated) throw new Error('Update failed');
			folder = updated;
			selectedFolder.set(updated);
			toast.success('Description saved');
		} catch (e) {
			console.error('SettingsTab: failed to save description', e);
			toast.error('Could not save description');
		} finally {
			savingDescription = false;
		}
	}

	async function saveSystemPrompt() {
		savingSystemPrompt = true;
		try {
			const updated = await setFolderDataExtensions(localStorage.token, folder, {
				system_prompt: systemPrompt
			});
			if (!updated) throw new Error('Update failed');
			folder = updated;
			selectedFolder.set(updated);
			toast.success('System prompt saved');
		} catch (e) {
			console.error('SettingsTab: failed to save system prompt', e);
			toast.error('Could not save system prompt');
		} finally {
			savingSystemPrompt = false;
		}
	}

	async function deleteProject() {
		deleting = true;
		try {
			const res = await deleteFolderById(localStorage.token, folder.id, true);
			if (!res) throw new Error('Delete failed');
			toast.success('Project deleted');
			selectedFolder.set(null);
			await goto('/');
		} catch (e) {
			console.error('SettingsTab: failed to delete project', e);
			toast.error('Could not delete project');
		} finally {
			deleting = false;
			showDeleteConfirm = false;
		}
	}
</script>

<div class="max-w-6xl mx-auto px-6 py-8">
	<div class="grid grid-cols-1 min-[900px]:grid-cols-[200px_minmax(0,1fr)] gap-8">
		<nav class="hidden min-[900px]:flex flex-col gap-1" aria-label="Settings sections">
			<button
				type="button"
				class="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-left hover:bg-gray-50 dark:hover:bg-gray-900 {activeSection ===
				'context'
					? 'bg-gray-100 dark:bg-gray-850'
					: ''}"
				aria-current={activeSection === 'context' ? 'page' : undefined}
				on:click={() => (activeSection = 'context')}
			>
				<svg
					viewBox="0 0 20 20"
					fill="none"
					stroke="currentColor"
					class="w-5 h-5"
					aria-hidden="true"
				>
					<rect x="3.5" y="3.5" width="13" height="13" rx="1.5" stroke-width="1.5" />
					<path d="M7 7.5h6M7 10h6M7 12.5h3.5" stroke-width="1.5" stroke-linecap="round" />
				</svg>
				Context
			</button>
			<button
				type="button"
				class="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-left hover:bg-gray-50 dark:hover:bg-gray-900 {activeSection ===
				'memory'
					? 'bg-gray-100 dark:bg-gray-850'
					: ''}"
				aria-current={activeSection === 'memory' ? 'page' : undefined}
				on:click={() => (activeSection = 'memory')}
			>
				<svg
					viewBox="0 0 20 20"
					fill="none"
					stroke="currentColor"
					class="w-5 h-5"
					aria-hidden="true"
				>
					<path d="M10 16.5a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13Z" stroke-width="1.5" />
					<path d="M10 6.5v3.75l2.5 1.5" stroke-width="1.5" stroke-linecap="round" />
				</svg>
				Memory
			</button>
			<button
				type="button"
				class="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-left hover:bg-gray-50 dark:hover:bg-gray-900 {activeSection ===
				'slack'
					? 'bg-gray-100 dark:bg-gray-850'
					: ''}"
				aria-current={activeSection === 'slack' ? 'page' : undefined}
				on:click={() => (activeSection = 'slack')}
			>
				<svg
					viewBox="0 0 20 20"
					fill="none"
					stroke="currentColor"
					class="w-5 h-5"
					aria-hidden="true"
				>
					<path
						d="M4 5.5A1.5 1.5 0 0 1 5.5 4h9A1.5 1.5 0 0 1 16 5.5v6a1.5 1.5 0 0 1-1.5 1.5H9l-3.5 3v-3H5.5A1.5 1.5 0 0 1 4 11.5v-6Z"
						stroke-width="1.5"
						stroke-linejoin="round"
					/>
					<path d="M7 8.5h.01M10 8.5h.01M13 8.5h.01" stroke-width="2" stroke-linecap="round" />
				</svg>
				Slack and Teams
			</button>
			<button
				type="button"
				class="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-left hover:bg-gray-50 dark:hover:bg-gray-900 {activeSection ===
				'connectors'
					? 'bg-gray-100 dark:bg-gray-850'
					: ''}"
				aria-current={activeSection === 'connectors' ? 'page' : undefined}
				on:click={() => (activeSection = 'connectors')}
			>
				<svg
					viewBox="0 0 20 20"
					fill="none"
					stroke="currentColor"
					class="w-5 h-5"
					aria-hidden="true"
				>
					<path
						d="M7.5 7.5 5.75 9.25a3 3 0 1 0 4.25 4.25l1.75-1.75M12.5 12.5l1.75-1.75a3 3 0 0 0-4.25-4.25L8.25 8.25"
						stroke-width="1.5"
						stroke-linecap="round"
					/>
				</svg>
				Connectors
			</button>
			<button
				type="button"
				class="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-left hover:bg-gray-50 dark:hover:bg-gray-900 {activeSection ===
				'skills'
					? 'bg-gray-100 dark:bg-gray-850'
					: ''}"
				aria-current={activeSection === 'skills' ? 'page' : undefined}
				on:click={() => (activeSection = 'skills')}
			>
				<svg
					viewBox="0 0 20 20"
					fill="none"
					stroke="currentColor"
					class="w-5 h-5"
					aria-hidden="true"
				>
					<rect x="4" y="4" width="5" height="5" rx="1" stroke-width="1.5" />
					<rect x="11" y="11" width="5" height="5" rx="1" stroke-width="1.5" />
					<path d="m8 12 4-4" stroke-width="1.5" stroke-linecap="round" />
				</svg>
				Skills
			</button>
		</nav>

		<div class="min-w-0">
			<nav
				class="flex min-[900px]:hidden gap-2 overflow-x-auto pb-1"
				aria-label="Settings sections"
			>
				{#each [['context', 'Context'], ['memory', 'Memory'], ['slack', 'Slack and Teams'], ['connectors', 'Connectors'], ['skills', 'Skills']] as [section, label]}
					<button
						type="button"
						class="shrink-0 rounded-lg px-3 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-900 {activeSection ===
						section
							? 'bg-gray-100 dark:bg-gray-850'
							: ''}"
						aria-current={activeSection === section ? 'page' : undefined}
						on:click={() => (activeSection = section)}
					>
						{label}
					</button>
				{/each}
			</nav>

			{#if activeSection === 'context'}
				<div class="flex flex-col gap-8">
					<div>
						<h2 class="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Name</h2>
						<div class="flex gap-2">
							<input
								type="text"
								class="flex-1 rounded-lg border border-gray-200 dark:border-gray-800 bg-transparent px-3 py-2 text-sm"
								bind:value={name}
								disabled={savingName}
							/>
							<button
								type="button"
								class="px-3 py-1.5 text-sm rounded-lg bg-gray-900 text-white dark:bg-white dark:text-gray-900 disabled:opacity-50"
								disabled={savingName}
								on:click={saveName}
							>
								Save
							</button>
						</div>
					</div>

					<div>
						<h2 class="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Description</h2>
						<textarea
							class="w-full rounded-lg border border-gray-200 dark:border-gray-800 bg-transparent p-3 text-sm resize-y min-h-[80px]"
							bind:value={description}
							disabled={savingDescription}
						></textarea>
						<button
							type="button"
							class="mt-2 px-3 py-1.5 text-sm rounded-lg bg-gray-900 text-white dark:bg-white dark:text-gray-900 disabled:opacity-50"
							disabled={savingDescription}
							on:click={saveDescription}
						>
							Save
						</button>
					</div>

					<div>
						<h2 class="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">System prompt</h2>
						<textarea
							class="w-full rounded-lg border border-gray-200 dark:border-gray-800 bg-transparent p-3 text-sm resize-y min-h-[120px] font-mono"
							bind:value={systemPrompt}
							disabled={savingSystemPrompt}
						></textarea>
						<button
							type="button"
							class="mt-2 px-3 py-1.5 text-sm rounded-lg bg-gray-900 text-white dark:bg-white dark:text-gray-900 disabled:opacity-50"
							disabled={savingSystemPrompt}
							on:click={saveSystemPrompt}
						>
							Save
						</button>
					</div>

					<div class="pt-4 border-t border-gray-100 dark:border-gray-850">
						<h2 class="text-sm font-medium text-red-500 mb-2">Delete project</h2>
						<p class="text-sm opacity-60 mb-3">
							This permanently deletes the project and all of its chats. This cannot be undone.
						</p>
						<button
							type="button"
							class="px-3 py-1.5 text-sm rounded-lg bg-red-600 text-white hover:bg-red-700 disabled:opacity-50"
							disabled={deleting}
							on:click={() => (showDeleteConfirm = true)}
						>
							Delete project
						</button>
					</div>
				</div>
			{:else if activeSection === 'memory'}
				<div
					class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-4"
				>
					<h2 class="text-base font-medium mb-2">Memory</h2>
					<p class="text-sm text-gray-500 dark:text-gray-400">
						Manage what this project remembers about you. Coming soon.
					</p>
				</div>
			{:else if activeSection === 'slack'}
				<div
					class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-4"
				>
					<h2 class="text-base font-medium mb-2">Slack and Teams</h2>
					<p class="text-sm text-gray-500 dark:text-gray-400">
						Connect this project to a Slack channel or Teams chat. Coming soon.
					</p>
				</div>
			{:else if activeSection === 'connectors'}
				<div
					class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-4"
				>
					<h2 class="text-base font-medium mb-2">Connectors</h2>
					<p class="text-sm text-gray-500 dark:text-gray-400">
						Attach external data sources to this project. Coming soon.
					</p>
				</div>
			{:else if activeSection === 'skills'}
				<div
					class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-4"
				>
					<h2 class="text-base font-medium mb-2">Skills</h2>
					<p class="text-sm text-gray-500 dark:text-gray-400">
						Turn on specific skills for chats in this project. Coming soon.
					</p>
				</div>
			{/if}
		</div>
	</div>
</div>

<ConfirmDialog bind:show={showDeleteConfirm} title="Delete project?" on:confirm={deleteProject}>
	<div class="text-sm text-gray-500 flex-1">
		This will permanently delete <span class="font-medium">{folder?.name}</span> and all of its chats.
	</div>
</ConfirmDialog>
