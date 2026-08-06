// DarkHorse fork · Wave A (P4-core) helper module.
//
// Read/write helpers for the DarkHorse-specific fields stored inside
// `folder.data` (see `FolderDataExtensions` in
// `$lib/components/folders/contract.ts`), plus small hash-routing
// helpers used by `ProjectTabs.svelte`.
//
// This file does NOT define `listFolderMemories` or
// `generateOverviewSummary` — those belong to Wave B
// (`$lib/apis/folders/darkhorse-p5.ts`).

import { updateFolderById } from '$lib/apis/folders';
import {
	DEFAULT_TAB,
	PROJECT_TABS,
	type FolderDataExtensions,
	type ProjectTab
} from '$lib/components/folders/contract';

/**
 * Read the DarkHorse extension fields off a folder object.
 *
 * Fails open: if `folder` or `folder.data` is missing/malformed, returns an
 * empty object rather than throwing, so callers never need to guard against
 * legacy folders that predate these fields.
 */
export function getFolderDataExtensions(folder: any): FolderDataExtensions {
	try {
		const data = folder?.data ?? {};
		return {
			description: data.description ?? undefined,
			system_prompt: data.system_prompt ?? undefined,
			overview_summary: data.overview_summary ?? undefined,
			overview_summary_generated_at: data.overview_summary_generated_at ?? undefined,
			knowledge_id: data.knowledge_id ?? undefined
		};
	} catch (e) {
		console.error('getFolderDataExtensions failed', e);
		return {};
	}
}

/**
 * Merge `patch` into the folder's existing `data` blob and persist via
 * `updateFolderById`. Returns the updated folder on success, or `null` on
 * failure (callers should toast the error and keep the previous UI state).
 */
export async function setFolderDataExtensions(
	token: string,
	folder: any,
	patch: Partial<FolderDataExtensions>
): Promise<any> {
	try {
		const nextData = {
			...(folder?.data ?? {}),
			...patch
		};

		const updated = await updateFolderById(token, folder.id, {
			name: folder?.name,
			data: nextData
		});

		return updated;
	} catch (e) {
		console.error('setFolderDataExtensions failed', e);
		return null;
	}
}

/**
 * Parse the current `location.hash` into a known `ProjectTab`, falling back
 * to `DEFAULT_TAB` (`overview`) for empty/unknown/malformed hashes.
 */
export function getActiveTabFromHash(hash: string): ProjectTab {
	try {
		const raw = (hash ?? '').replace('#', '').trim();
		if (PROJECT_TABS.includes(raw as ProjectTab)) {
			return raw as ProjectTab;
		}
		return DEFAULT_TAB;
	} catch (e) {
		console.error('getActiveTabFromHash failed', e);
		return DEFAULT_TAB;
	}
}

/**
 * Push the given tab into `location.hash` without triggering SvelteKit
 * navigation (uses `history.replaceState` under the hood).
 */
export function setActiveTabHash(tab: ProjectTab): void {
	try {
		if (typeof window === 'undefined') return;
		const url = new URL(window.location.href);
		url.hash = tab;
		window.history.replaceState(window.history.state, '', url.toString());
	} catch (e) {
		console.error('setActiveTabHash failed', e);
	}
}

/**
 * P4c: start a new chat inside the given folder from an inline composer
 * (Overview tab's launcher). Wraps OWUI's existing `createNewChat` API so
 * we don't touch upstream chat code — we just create the chat row with a
 * single user message and let the normal chat page take over.
 *
 * Returns the new chat id, or `null` on failure (caller is expected to
 * toast an error and stay put).
 */
export async function startFolderChat(
	token: string,
	folder: { id: string; data?: any } | null,
	prompt: string,
	model?: string
): Promise<string | null> {
	try {
		if (!folder?.id || !prompt?.trim()) return null;

		// Lazy import so this helper stays cheap for callers that never use it.
		const { createNewChat } = await import('$lib/apis/chats');

		const chosenModel =
			model?.trim() ||
			folder?.data?.model_ids?.[0] ||
			'cloud/gemini-flash';

		const now = Math.floor(Date.now() / 1000);
		const userMessageId = crypto.randomUUID();

		const chat = {
			title: prompt.slice(0, 60) || 'New chat',
			models: [chosenModel],
			messages: [
				{
					id: userMessageId,
					parentId: null,
					childrenIds: [],
					role: 'user',
					content: prompt,
					timestamp: now,
					models: [chosenModel]
				}
			],
			history: {
				messages: {
					[userMessageId]: {
						id: userMessageId,
						parentId: null,
						childrenIds: [],
						role: 'user',
						content: prompt,
						timestamp: now,
						models: [chosenModel]
					}
				},
				currentId: userMessageId
			},
			params: {},
			files: [],
			timestamp: now * 1000
		};

		const created = await createNewChat(token, chat, folder.id).catch(() => null);
		return created?.id ?? null;
	} catch (e) {
		console.error('startFolderChat failed', e);
		return null;
	}
}
