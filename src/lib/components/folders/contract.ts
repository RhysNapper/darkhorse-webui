// DarkHorse fork · project (folder) tab shell contract
// Written by S0 before Wave A / Wave B branch. Neither wave may modify this file.
// P4b (2026-08-06) added `right_rail_collapsed` — additive/optional, contract stable.
// See PATCHES.md for context.

// P4c: 'chat' dropped — chat now lives inline on the Overview tab (Perplexity parity).
// Old ChatTab.svelte remains on disk (unreferenced) as a rollback breadcrumb.
export type ProjectTab = 'overview' | 'files' | 'brain' | 'settings' | 'chat';

export const PROJECT_TABS: ProjectTab[] = ['overview', 'files', 'brain', 'settings'];

export const DEFAULT_TAB: ProjectTab = 'overview';

// Fields DarkHorse writes into folder.data (upstream ignores unknown keys).
export interface FolderDataExtensions {
	description?: string;
	system_prompt?: string;
	overview_summary?: string;
	overview_summary_generated_at?: string; // ISO-8601
	// Wave 2 hook — link folder to a knowledge collection
	knowledge_id?: string;
	// P4b polish — user's right-rail collapse preference on Overview tab
	right_rail_collapsed?: boolean;
}

// Wave B exports; Wave A consumes via dynamic import in OverviewTab / BrainTab.
export interface OverviewSummarizer {
	(folderId: string, opts?: { force?: boolean }): Promise<string | null>;
}

export interface BrainMemoryRow {
	id: string;
	memory: string;
	created_at: string;
	score?: number;
}

export interface BrainFetcher {
	(folderId: string): Promise<BrainMemoryRow[]>;
}

// Hook markers Wave A leaves in Overview/ProjectTabs for the integration merge.
export const HOOK_SUMMARY_MARKER = '<!-- P5-hook: summary -->';
export const HOOK_BRAIN_TAB_MARKER = '<!-- P5-hook: brain-tab -->';
