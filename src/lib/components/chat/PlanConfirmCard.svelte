<script lang="ts">
	import { createEventDispatcher, getContext, onDestroy, onMount } from 'svelte';

	import Markdown from '$lib/components/chat/Messages/Markdown.svelte';
	import XMark from '$lib/components/icons/XMark.svelte';

	const i18n = getContext('i18n');
	const dispatch = createEventDispatcher();

	export let id = '';
	export let title = '';
	export let body = '';
	export let action = '';
	export let denyAction = '';
	export let detached = false;

	let resolved = false;

	const resolve = (approved: boolean) => {
		if (resolved) return;
		if (detached && approved) return;

		resolved = true;
		dispatch('resolve', { id, approved });
	};

	const handleKeydown = (event: KeyboardEvent) => {
		if (!(event.ctrlKey || event.metaKey)) return;
		if (detached && event.key === 'Enter') return;

		if (event.key === 'Enter') {
			event.preventDefault();
			event.stopPropagation();
			resolve(true);
		} else if (event.key === 'Escape') {
			event.preventDefault();
			event.stopPropagation();
			resolve(false);
		}
	};

	onMount(() => {
		window.addEventListener('keydown', handleKeydown);
	});

	onDestroy(() => {
		window.removeEventListener('keydown', handleKeydown);
	});
</script>

<div
	class="fixed inset-0 z-[99999999] flex items-center justify-center bg-black/60 px-2 py-6"
	role="presentation"
>
	<div
		class="flex max-h-[calc(100dvh-3rem)] w-full max-w-[42rem] flex-col overflow-hidden rounded-3xl border border-white bg-white shadow-3xl dark:border-gray-900 dark:bg-gray-950"
		role="dialog"
		aria-modal="true"
		aria-label={title || $i18n.t('Plan confirmation')}
	>
		<div class="flex items-center justify-between gap-4 px-5 pt-5 pb-3">
			<div class="min-w-0 text-base font-medium text-gray-900 dark:text-gray-100">{title}</div>
			<button
				type="button"
				class="shrink-0 rounded-lg p-1 text-gray-500 transition hover:bg-gray-100 hover:text-gray-700 dark:text-gray-400 dark:hover:bg-gray-800 dark:hover:text-gray-200"
				aria-label={$i18n.t('Close')}
				on:click={() => resolve(false)}
			>
				<XMark className="size-4" />
			</button>
		</div>

		<div
			class="min-h-0 flex-1 overflow-y-auto px-5 pb-3 text-sm text-gray-700 [scrollbar-gutter:stable] dark:text-gray-300"
		>
			<Markdown id={`plan-${id}`} content={body} />
		</div>

		{#if detached}
			<div
				class="flex flex-col gap-3 border-t border-gray-100 px-5 py-4 sm:flex-row sm:items-center sm:justify-between dark:border-gray-800"
			>
				<div class="text-xs text-gray-500 dark:text-gray-400">
					{$i18n.t(
						'This plan can no longer be approved because the page reloaded. Send a new message to continue.'
					)}
				</div>
				<button
					type="button"
					class="shrink-0 self-end rounded-full bg-gray-100 px-3 py-1.5 text-sm font-normal text-gray-800 transition hover:bg-gray-200 sm:self-auto dark:bg-gray-850 dark:text-white dark:hover:bg-gray-800"
					on:click={() => resolve(false)}
				>
					{$i18n.t('Dismiss')}
				</button>
			</div>
		{:else}
			<div class="flex justify-end gap-2 border-t border-gray-100 px-5 py-4 dark:border-gray-800">
				<button
					type="button"
					class="inline-flex items-center gap-2 rounded-full bg-gray-100 px-3 py-1.5 text-sm font-normal text-gray-800 transition hover:bg-gray-200 dark:bg-gray-850 dark:text-white dark:hover:bg-gray-800"
					on:click={() => resolve(false)}
				>
					<span>{$i18n.t(denyAction)}</span>
					<span class="text-xs text-gray-400 dark:text-gray-500">^Esc</span>
				</button>
				<button
					type="button"
					class="inline-flex items-center gap-2 rounded-full bg-gray-900 px-3 py-1.5 text-sm font-normal text-gray-100 transition hover:bg-gray-900/90 dark:bg-gray-100 dark:text-gray-800 dark:hover:bg-gray-100/90"
					on:click={() => resolve(true)}
				>
					<span>{$i18n.t(action)}</span>
					<span class="text-xs text-gray-300 dark:text-gray-500">^Enter</span>
				</button>
			</div>
		{/if}
	</div>
</div>
