<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { onDestroy, onMount } from 'svelte';
	import { toast } from 'svelte-sonner';

	import Spinner from '$lib/components/common/Spinner.svelte';
	import ProjectTabs from '$lib/components/folders/ProjectTabs.svelte';
	import { getFolderById } from '$lib/apis/folders';
	import { selectedFolder } from '$lib/stores';

	let ready = false;

	onMount(async () => {
		const folderId = $page.params.folderId;
		if (!folderId) {
			await goto('/');
			return;
		}

		// The sidebar click handler already fetches the folder and sets
		// `selectedFolder` before navigating here; refetching would duplicate
		// the request and re-trigger the sidebar's folder refresh.
		if ($selectedFolder?.id !== folderId) {
			const folder = await getFolderById(localStorage.token, folderId).catch((error) => {
				toast.error(`${error}`);
				return null;
			});

			if (!folder) {
				await goto('/');
				return;
			}

			await selectedFolder.set(folder);
		}

		ready = true;
	});

	onDestroy(() => {
		selectedFolder.set(null);
	});
</script>

<svelte:head>
	<title>{$selectedFolder?.name ?? 'Project'}</title>
</svelte:head>

{#if ready}
	<ProjectTabs folder={$selectedFolder} />
{:else}
	<div class="w-full h-screen flex items-center justify-center">
		<Spinner />
	</div>
{/if}
