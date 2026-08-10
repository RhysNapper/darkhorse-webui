<script lang="ts">
	import { getContext, onDestroy, onMount } from 'svelte';
	import type { Readable } from 'svelte/store';

	import ChevronDown from '$lib/components/icons/ChevronDown.svelte';
	import Sparkles from '$lib/components/icons/Sparkles.svelte';
	import {
		isLiveSubagentStatus,
		type SubagentStatus
	} from '$lib/components/chat/Messages/subagentStatus';

	const i18n =
		getContext<Readable<{ t: (value: string, options?: Record<string, unknown>) => string }>>(
			'i18n'
		);

	export let statusHistory: { subagent_status?: SubagentStatus }[] = [];
	export let subagentStatuses: Record<string, SubagentStatus> = {};

	let expanded = false;
	let now = Date.now() / 1000;
	let timer: ReturnType<typeof setInterval> | null = null;

	const mergeStatus = (
		statuses: Record<string, SubagentStatus>,
		incoming: SubagentStatus | undefined
	): Record<string, SubagentStatus> => {
		if (!incoming?.delegation_id) {
			return statuses;
		}

		const existing = statuses[incoming.delegation_id];
		if (existing?.ended_at != null && incoming.ended_at == null) {
			return statuses;
		}

		return {
			...statuses,
			[incoming.delegation_id]: {
				...existing,
				...incoming
			}
		};
	};

	$: rows = (() => {
		let statuses: Record<string, SubagentStatus> = {};
		for (const status of statusHistory ?? []) {
			statuses = mergeStatus(statuses, status?.subagent_status);
		}
		for (const status of Object.values(subagentStatuses ?? {})) {
			statuses = mergeStatus(statuses, status);
		}
		return Object.values(statuses).sort((a, b) => a.started_at - b.started_at);
	})();
	$: liveDelegationIds = new Set(Object.keys(subagentStatuses ?? {}));
	$: runningCount = rows.filter((row) => isLiveSubagentStatus(row, liveDelegationIds)).length;

	const stopTimer = () => {
		if (timer) {
			clearInterval(timer);
			timer = null;
		}
	};

	const syncTimer = () => {
		if (typeof window === 'undefined') {
			return;
		}

		if (rows.some((row) => isLiveSubagentStatus(row, liveDelegationIds))) {
			now = Date.now() / 1000;
			if (!timer) {
				timer = setInterval(() => {
					now = Date.now() / 1000;
				}, 1000);
			}
		} else {
			stopTimer();
		}
	};

	$: (rows, syncTimer());

	onMount(() => {
		syncTimer();
	});

	onDestroy(stopTimer);

	const elapsed = (row: SubagentStatus) => {
		const seconds = Math.max(0, Math.floor((row.ended_at ?? now) - row.started_at));
		const minutes = Math.floor(seconds / 60);
		const remainder = seconds % 60;
		return minutes > 0 ? `${minutes}m ${remainder}s` : `${remainder}s`;
	};
</script>

{#if rows.length > 0}
	<div class="w-full min-w-0 pb-1">
		<button
			type="button"
			class="w-full min-w-0 flex items-center gap-2 text-left text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-300 transition-colors"
			aria-expanded={expanded}
			on:click={() => (expanded = !expanded)}
		>
			<Sparkles className="size-3.5 shrink-0" />
			<span class="text-[0.75rem] font-normal shrink-0">
				{$i18n.t('Awaiting {{count}} subagents', { count: runningCount })}
			</span>
			<span class="min-w-0 flex-1"></span>
			<ChevronDown
				className="size-3 text-gray-400 dark:text-gray-600 shrink-0 transition-transform duration-150 {expanded
					? 'rotate-180'
					: ''}"
			/>
		</button>

		{#if expanded}
			<div class="mt-2 ml-3 border-l border-gray-100 dark:border-white/8 pl-3 space-y-1">
				{#each rows as row (row.delegation_id)}
					<div
						class="min-w-0 flex items-center gap-1.5 text-[0.75rem] text-gray-500 dark:text-gray-400"
					>
						<Sparkles className="size-3 shrink-0 text-gray-400 dark:text-gray-600" />
						<span class="shrink-0 font-normal text-gray-600 dark:text-gray-300">{row.name}</span>
						<span class="shrink-0 text-gray-300 dark:text-gray-600">·</span>
						<span class="min-w-0 flex-1 truncate">{row.activity}</span>
						{#if isLiveSubagentStatus(row, liveDelegationIds)}
							<span class="shrink-0 font-mono text-[0.6875rem] text-gray-400 dark:text-gray-600"
								>{elapsed(row)}</span
							>
						{:else if row.ended_at == null}
							<span class="shrink-0 text-[0.6875rem] text-gray-400 dark:text-gray-600"
								>{$i18n.t('Interrupted after reload')}</span
							>
						{:else}
							<span class="shrink-0 text-[0.6875rem] text-gray-400 dark:text-gray-600"
								>{row.outcome}</span
							>
						{/if}
					</div>
				{/each}
			</div>
		{/if}
	</div>
{/if}
