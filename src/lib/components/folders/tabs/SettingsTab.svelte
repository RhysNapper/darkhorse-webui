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

<div class="max-w-3xl mx-auto px-6 py-8 flex flex-col gap-8">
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

<ConfirmDialog
	bind:show={showDeleteConfirm}
	title="Delete project?"
	on:confirm={deleteProject}
>
	<div class="text-sm text-gray-500 flex-1">
		This will permanently delete <span class="font-medium">{folder?.name}</span> and all of its
		chats.
	</div>
</ConfirmDialog>
