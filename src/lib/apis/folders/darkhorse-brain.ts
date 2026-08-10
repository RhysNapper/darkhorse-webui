import { WEBUI_API_BASE_URL } from '$lib/constants';

export type BrainCategory = 'concept' | 'entity' | 'workstream';

export type BrainMemory = {
	id: string;
	text: string;
	category: BrainCategory;
	created_at?: string;
	updated_at?: string;
};

export type BrainMemoriesResponse = {
	items: BrainMemory[];
	total: number;
	degraded: boolean;
};

export type UntagBrainMemoryResponse = {
	ok: boolean;
	memory_id: string;
	not_found?: boolean;
	degraded?: boolean;
};

type BrainMemoriesOptions = {
	category?: BrainCategory;
	page?: number;
	pageSize?: number;
};

async function responseError(response: Response): Promise<Error & { status?: number }> {
	let detail = '';

	try {
		const body = await response.json();
		detail = body?.detail ?? body?.message ?? '';
	} catch {
		// Keep the HTTP status as the useful error when a response has no JSON body.
	}

	const error = new Error(
		detail || `Brain request failed with status ${response.status}`
	) as Error & {
		status?: number;
	};
	error.status = response.status;
	return error;
}

/** Read project-scoped Brain memories using B1's locked backend contract. */
export async function getFolderBrainMemories(
	token: string,
	folderId: string,
	options: BrainMemoriesOptions = {}
): Promise<BrainMemoriesResponse> {
	const params = new URLSearchParams({
		page: String(options.page ?? 1),
		page_size: String(options.pageSize ?? 200)
	});

	if (options.category) params.set('category', options.category);

	const response = await fetch(
		`${WEBUI_API_BASE_URL}/darkhorse/brain/${encodeURIComponent(folderId)}/memories?${params.toString()}`,
		{
			method: 'GET',
			headers: {
				Accept: 'application/json',
				'Content-Type': 'application/json',
				Authorization: `Bearer ${token}`
			}
		}
	);

	if (!response.ok) throw await responseError(response);

	const data = await response.json();
	return {
		items: Array.isArray(data?.items) ? data.items : [],
		total: Number.isFinite(Number(data?.total)) ? Number(data.total) : 0,
		degraded: Boolean(data?.degraded)
	};
}

/** Remove only a project's Brain tag. The memory remains available globally. */
export async function untagFolderBrainMemory(
	token: string,
	folderId: string,
	memoryId: string
): Promise<UntagBrainMemoryResponse> {
	const response = await fetch(
		`${WEBUI_API_BASE_URL}/darkhorse/brain/memory/${encodeURIComponent(memoryId)}/untag`,
		{
			method: 'POST',
			headers: {
				Accept: 'application/json',
				'Content-Type': 'application/json',
				Authorization: `Bearer ${token}`
			},
			body: JSON.stringify({ folder_id: folderId })
		}
	);

	if (!response.ok) throw await responseError(response);

	return response.json();
}
