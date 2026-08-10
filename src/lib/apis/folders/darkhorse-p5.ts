// DarkHorse fork · P5 (Wave B) — Brain tab + Overview auto-summary
//
// Additive-only module. Does NOT import from `./darkhorse` (Wave A's file) or
// any Wave A component. Exports two functions consumed (via dynamic import)
// by Wave A's OverviewTab.svelte and this wave's BrainTab.svelte:
//
//   - listFolderMemories       (BrainFetcher)
//   - generateOverviewSummary  (OverviewSummarizer)
//
// Every network call is wrapped in try/catch and fails open (empty array /
// cached value / null) — a broken backend must never break the UI.

import { WEBUI_API_BASE_URL } from '$lib/constants';
import { getFolderById, getSharedFolderChats, updateFolderById } from '$lib/apis/folders';
import type { OverviewSummarizer } from '$lib/components/folders/contract';

// P8: listFolderMemories was removed. It POSTed to
// `/api/v1/functions/list_folder_memories/run`, but OWUI has no such HTTP
// endpoint — functions are chat-pipeline filters/actions, not queryable
// routes. The read path will return via a future backend endpoint that talks
// directly to mem0 with folder_id tagging.

/**
 * generateOverviewSummary
 *
 * Client-side summary generation for a folder's Overview tab. Caches the
 * result onto folder.data.overview_summary via a direct updateFolderById
 * call (Wave A's setFolderDataExtensions helper lives in darkhorse.ts, which
 * this wave must not import — so we mutate folder.data directly instead).
 *
 * On any error along the way, fails open by returning the last cached
 * summary (or null if none exists) rather than throwing.
 */
export const generateOverviewSummary: OverviewSummarizer = async (
	folderId: string,
	opts?: { force?: boolean }
): Promise<string | null> => {
	let folder: any = null;

	try {
		folder = await getFolderById(localStorage.token, folderId);
	} catch (err) {
		console.error('[darkhorse-p5] generateOverviewSummary: failed to load folder:', err);
		return null;
	}

	if (!folder) return null;

	const cached: string | null = folder?.data?.overview_summary ?? null;
	if (cached && !opts?.force) {
		return cached;
	}

	try {
		let chatTitles: string[] = [];
		try {
			const chats = await getSharedFolderChats(localStorage.token, folderId, {
				page: 1,
				sortBy: 'updated_at',
				sortDir: 'desc'
			});
			if (Array.isArray(chats)) {
				chatTitles = chats.map((c: any) => c?.title).filter(Boolean);
			} else if (Array.isArray(chats?.chats)) {
				chatTitles = chats.chats.map((c: any) => c?.title).filter(Boolean);
			}
		} catch (err) {
			console.warn(
				'[darkhorse-p5] generateOverviewSummary: failed to load recent chats, continuing:',
				err
			);
			chatTitles = [];
		}

		const description: string = folder?.data?.description || 'none';
		const titlesText = chatTitles.length > 0 ? chatTitles.join(', ') : 'none';

		const prompt = `Summarize this project (folder) in 2-3 sentences. Recent chats: ${titlesText}. Description: ${description}.`;

		const res = await fetch(`${WEBUI_API_BASE_URL}/chat/completions`, {
			method: 'POST',
			headers: {
				'Content-Type': 'application/json',
				Authorization: `Bearer ${localStorage.token}`
			},
			body: JSON.stringify({
				model: 'cloud/gemini-flash',
				messages: [{ role: 'user', content: prompt }],
				stream: false,
				max_tokens: 200
			})
		});

		if (!res.ok) {
			return cached;
		}

		const j = await res.json();
		let text: string = j?.choices?.[0]?.message?.content ?? '';
		text = text.trim().slice(0, 600);

		if (!text) {
			return cached;
		}

		try {
			await updateFolderById(localStorage.token, folderId, {
				data: {
					...folder.data,
					overview_summary: text,
					overview_summary_generated_at: new Date().toISOString()
				}
			});
		} catch (err) {
			console.error(
				'[darkhorse-p5] generateOverviewSummary: failed to persist summary, returning it anyway:',
				err
			);
		}

		return text;
	} catch (err) {
		console.error('[darkhorse-p5] generateOverviewSummary failed, returning cached value:', err);
		return cached;
	}
};
