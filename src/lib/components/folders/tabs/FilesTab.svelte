<!--
  DarkHorse fork · P5c + P6

  Files tab: visual knowledge-collection tree plus a project-scoped file list.
  Uploads create and persist a collection on first use, while every backend
  operation remains contained so a failed request never breaks the tab. P6 adds
  collection selection feedback, reusable file previews, and filename repair.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';

	import { uploadFile } from '$lib/apis/files';
	import { addFileToKnowledgeById, createNewKnowledge, getKnowledgeById } from '$lib/apis/knowledge';
	import FileItemModal from '$lib/components/common/FileItemModal.svelte';
	import { getFolderDataExtensions, setFolderDataExtensions } from '$lib/apis/folders/darkhorse';
	import ChevronDown from '$lib/components/icons/ChevronDown.svelte';
	import Document from '$lib/components/icons/Document.svelte';
	import Folder from '$lib/components/icons/Folder.svelte';

	export let folder: any;

	$: ext = getFolderDataExtensions(folder);

	let loading = true;
	let loadError = false;
	let files: any[] = [];
	let fileInput: HTMLInputElement;
	let treeExpanded = true;
	let draggingFiles = false;
	let dragDepth = 0;
	let uploading = false;
	let collectionCreationAttempted = false;
	let selectedCollectionId: string | undefined;
	let selectedFile: any = null;
	let showFileItemModal = false;

	$: if (selectedCollectionId === undefined && ext.knowledge_id) {
		selectedCollectionId = ext.knowledge_id;
	}

	function formatSize(bytes: number | undefined): string {
		if (bytes === undefined || bytes === null || Number.isNaN(bytes)) return '—';
		if (bytes < 1024) return `${bytes} B`;
		const units = ['KB', 'MB', 'GB', 'TB'];
		let value = bytes;
		let i = -1;
		do {
			value /= 1024;
			i++;
		} while (value >= 1024 && i < units.length - 1);
		return `${value.toFixed(1)} ${units[i]}`;
	}

	function formatDate(ts: number | string | undefined): string {
		if (!ts) return '—';
		try {
			const ms = typeof ts === 'number' ? (ts > 1e12 ? ts : ts * 1000) : Date.parse(ts);
			return new Date(ms).toLocaleString();
		} catch {
			return '—';
		}
	}

	function fileName(file: any): string {
		return file?.meta?.name ?? file?.filename ?? file?.meta?.original_name ?? file?.id ?? 'Untitled';
	}

	function fileModifiedTitle(file: any): string {
		return `Modified: ${formatDate(file?.updated_at ?? file?.meta?.updated_at ?? file?.created_at)}`;
	}

	async function loadFiles(knowledgeId = ext.knowledge_id) {
		loading = true;
		loadError = false;
		files = [];

		try {
			if (!knowledgeId) return;

			const knowledge = await getKnowledgeById(localStorage.token, knowledgeId);
			files = knowledge?.files ?? [];
		} catch (e) {
			console.error('FilesTab: failed to load knowledge files', e);
			loadError = true;
			files = [];
		} finally {
			loading = false;
		}
	}

	async function ensureKnowledgeCollection(): Promise<string | null> {
		if (ext.knowledge_id) return ext.knowledge_id;
		if (collectionCreationAttempted) return null;

		collectionCreationAttempted = true;

		try {
			const token = localStorage.token;
			const knowledge = await createNewKnowledge(
				token,
				folder?.name ?? 'Untitled project',
				'Auto-created by Files tab',
				[]
			);
			const knowledgeId = knowledge?.id;
			if (!knowledgeId) throw new Error('Collection creation returned no ID');

			const persistedFolder = await setFolderDataExtensions(token, folder, { knowledge_id: knowledgeId });
			if (!persistedFolder) throw new Error('Could not save the collection link');

			// Keep this tab reactive immediately, even when its parent retains the prior folder object.
			folder = {
				...folder,
				data: {
					...(folder?.data ?? {}),
					knowledge_id: knowledgeId
				}
			};
			selectedCollectionId = knowledgeId;

			return knowledgeId;
		} catch (e) {
			console.error('FilesTab: failed to create knowledge collection', e);
			toast.error('Could not create a knowledge collection');
			return null;
		}
	}

	// Hard cap on how long we'll wait for the backend RAG stream per file.
	// Large PDFs can take minutes to parse+embed; if the stream stalls, we
	// unstick the UI rather than lock the button forever. The file has usually
	// been uploaded and queued for processing regardless.
	const UPLOAD_TIMEOUT_MS = 3 * 60 * 1000;
	let uploadCancelled = false;

	function withTimeout<T>(promise: Promise<T>, ms: number, label: string): Promise<T> {
		return new Promise<T>((resolve, reject) => {
			const timer = setTimeout(() => reject(new Error(`${label} timed out after ${ms}ms`)), ms);
			promise.then(
				(value) => {
					clearTimeout(timer);
					resolve(value);
				},
				(err) => {
					clearTimeout(timer);
					reject(err);
				}
			);
		});
	}

	function cancelUpload() {
		uploadCancelled = true;
		uploading = false;
		toast('Upload cancelled — background processing may still complete');
	}

	async function uploadSelectedFiles(selectedFiles: File[]) {
		if (uploading || selectedFiles.length === 0) return;

		uploading = true;
		uploadCancelled = false;
		try {
			const knowledgeId = await ensureKnowledgeCollection();
			if (!knowledgeId) return;

			for (const file of selectedFiles) {
				if (uploadCancelled) break;
				try {
					const uploadedFile = await withTimeout(
						uploadFile(localStorage.token, file),
						UPLOAD_TIMEOUT_MS,
						`Upload of ${file.name}`
					);
					const fileId = uploadedFile?.id;
					if (!fileId || uploadedFile?.error) throw new Error('Upload returned no usable file ID');

					const linkedFile = await addFileToKnowledgeById(localStorage.token, knowledgeId, fileId);
					if (!linkedFile) throw new Error('Could not add file to knowledge collection');

					toast.success(`Uploaded ${file.name}`);
				} catch (e: any) {
					const msg = String(e?.message ?? e ?? '');
					if (msg.includes('timed out')) {
						console.warn(`FilesTab: ${msg} — background processing may still complete`);
						toast(`${file.name}: still processing in background`);
					} else {
						console.error(`FilesTab: failed to upload ${file.name}`, e);
						toast.error(`Could not upload ${file.name}`);
					}
				}
			}
		} catch (e) {
			// This defensive guard keeps unexpected client errors fail-open as well.
			console.error('FilesTab: unexpected upload error', e);
		} finally {
			uploading = false;
			uploadCancelled = false;
			await loadFiles();
		}
	}

	function openFilePicker() {
		if (!uploading) fileInput?.click();
	}

	function handleFileInput() {
		const selectedFiles = fileInput?.files ? Array.from(fileInput.files) : [];
		if (fileInput) fileInput.value = '';
		uploadSelectedFiles(selectedFiles);
	}

	function handleDragEnter(event: DragEvent) {
		event.preventDefault();
		if (!event.dataTransfer?.types.includes('Files')) return;
		dragDepth += 1;
		draggingFiles = true;
	}

	function handleDragOver(event: DragEvent) {
		event.preventDefault();
		if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy';
	}

	function handleDragLeave(event: DragEvent) {
		event.preventDefault();
		dragDepth = Math.max(0, dragDepth - 1);
		if (dragDepth === 0) draggingFiles = false;
	}

	function handleDrop(event: DragEvent) {
		event.preventDefault();
		dragDepth = 0;
		draggingFiles = false;
		uploadSelectedFiles(event.dataTransfer?.files ? Array.from(event.dataTransfer.files) : []);
	}

	function openFilePreview(file: any) {
		selectedFile = {
			id: file?.id,
			name: fileName(file),
			type: 'file',
			size: file?.meta?.size ?? file?.size,
			meta: file?.meta
		};
		showFileItemModal = true;
	}

	function handleFileRowKeydown(event: KeyboardEvent, file: any) {
		if (event.key === 'Enter' || event.key === ' ') {
			event.preventDefault();
			openFilePreview(file);
		}
	}

	onMount(() => {
		loadFiles();
	});
</script>

<FileItemModal bind:show={showFileItemModal} item={selectedFile} edit={false} />

<div class="max-w-6xl mx-auto px-6 py-8">
	<div class="grid grid-cols-[260px_minmax(0,1fr)] gap-8 max-[900px]:grid-cols-1">
		<aside class="max-[900px]:hidden" aria-label="File collection tree">
			<button
				type="button"
				class="flex w-full items-center gap-1.5 rounded-lg px-2 py-2 text-left text-sm font-medium text-gray-800 hover:bg-gray-100 dark:text-gray-100 dark:hover:bg-gray-900"
				aria-expanded={treeExpanded}
				on:click={() => (treeExpanded = !treeExpanded)}
			>
				<ChevronDown
					className={`size-3.5 shrink-0 text-gray-500 transition-transform dark:text-gray-400 ${treeExpanded ? '' : '-rotate-90'}`}
				/>
				<Folder className="size-4 shrink-0 text-gray-500 dark:text-gray-400" />
				<span>Files</span>
			</button>

			{#if treeExpanded && ext.knowledge_id}
				<button
					type="button"
					class={`ml-4 mt-1 flex w-[calc(100%-1rem)] items-center gap-2 rounded-lg px-2 py-2 text-left text-sm transition-colors ${
						selectedCollectionId === ext.knowledge_id
							? 'bg-gray-100 font-medium text-gray-800 dark:bg-gray-900 dark:text-gray-100'
							: 'font-normal text-gray-600 hover:bg-gray-50 dark:text-gray-300 dark:hover:bg-gray-900'
					}`}
					on:click={() => (selectedCollectionId = ext.knowledge_id)}
				>
					<ChevronDown className="size-3.5 shrink-0 -rotate-90 text-gray-500 dark:text-gray-400" />
					<Folder className="size-4 shrink-0 text-gray-500 dark:text-gray-400" />
					<span class="truncate" title={`collection_${ext.knowledge_id}`}>collection_{ext.knowledge_id}</span>
				</button>
			{/if}
		</aside>

		<main
			class="relative min-w-0"
			on:dragenter={handleDragEnter}
			on:dragover={handleDragOver}
			on:dragleave={handleDragLeave}
			on:drop={handleDrop}
		>
			<input bind:this={fileInput} type="file" multiple hidden on:change={handleFileInput} />

			<div class="mb-5 flex items-start justify-between gap-4">
				<div>
					<h2 class="text-lg font-medium text-gray-900 dark:text-white">Files</h2>
					<p class="mt-0.5 text-xs text-gray-500 dark:text-gray-400">
						{files.length} item{files.length === 1 ? '' : 's'}
					</p>
				</div>
				<div class="flex shrink-0 items-center gap-3">
					{#if uploading}
						<span class="text-xs text-gray-500 dark:text-gray-400">Uploading…</span>
						<button
							type="button"
							class="rounded-lg px-2 py-1 text-xs text-gray-600 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-800"
							on:click={cancelUpload}
						>
							Cancel
						</button>
					{/if}
					<button
						type="button"
						class="rounded-lg bg-gray-900 px-3 py-1.5 text-sm font-medium text-white transition-colors hover:bg-gray-700 disabled:cursor-not-allowed disabled:opacity-50 dark:bg-white dark:text-gray-900 dark:hover:bg-gray-200"
						disabled={uploading}
						on:click={openFilePicker}
					>
						+ New
					</button>
				</div>
			</div>

			<div class="border-t border-gray-100 dark:border-gray-850">
				{#if loading}
					<div class="py-5 text-sm opacity-60">Loading files…</div>
				{:else if loadError}
					<div class="py-5 text-sm opacity-60">
						Couldn't load files for this project. Please try again later.
					</div>
				{:else if !ext.knowledge_id}
					<div class="py-5 text-sm opacity-60">
						This project is not yet linked to a knowledge collection.
					</div>
				{:else}
					<button
						type="button"
						class={`flex min-h-11 w-full items-center gap-2 border-b border-gray-100 px-2 py-2 text-left text-sm transition-colors dark:border-gray-850 ${
							selectedCollectionId === ext.knowledge_id
								? 'bg-gray-100 font-medium text-gray-800 dark:bg-gray-900 dark:text-gray-100'
								: 'font-normal text-gray-800 hover:bg-gray-50 dark:text-gray-100 dark:hover:bg-gray-900'
						}`}
						title={`collection_${ext.knowledge_id}`}
						on:click={() => (selectedCollectionId = ext.knowledge_id)}
					>
						<Folder className="size-4 shrink-0 text-gray-500 dark:text-gray-400" />
						<span class="truncate">collection_{ext.knowledge_id}</span>
					</button>

					{#if files.length === 0}
						<div class="py-5 text-sm opacity-60">This knowledge collection has no files yet.</div>
					{:else}
						{#each files as file}
							<div
								class="flex min-h-11 cursor-pointer items-center gap-2 border-b border-gray-100 px-2 py-2 text-sm transition-colors hover:bg-gray-50 dark:border-gray-850 dark:hover:bg-gray-900"
								title={`${fileName(file)} — ${fileModifiedTitle(file)}`}
								role="button"
								tabindex="0"
								on:click={() => openFilePreview(file)}
								on:keydown={(event) => handleFileRowKeydown(event, file)}
							>
								<Document className="size-4 shrink-0 text-gray-500 dark:text-gray-400" />
								<span class="min-w-0 flex-1 truncate text-gray-800 dark:text-gray-100" title={fileName(file)}>{fileName(file)}</span>
								<span class="shrink-0 text-xs text-gray-500 dark:text-gray-400">
									{formatSize(file?.meta?.size ?? file?.size)}
								</span>
							</div>
						{/each}
					{/if}
				{/if}
			</div>

			{#if draggingFiles}
				<div
					class="pointer-events-none absolute inset-0 z-10 flex items-center justify-center rounded-xl border-2 border-dashed border-gray-400 bg-white/90 text-sm font-medium text-gray-700 dark:border-gray-500 dark:bg-gray-950/90 dark:text-gray-200"
				>
					Drop files to upload
				</div>
			{/if}
		</main>
	</div>
</div>
