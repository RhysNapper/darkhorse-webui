// DarkHorse fork · P6 — best-effort repair for filenames mangled during RAG ingest.
//
// The backend may abbreviate a name after parsing. This client shim restores the
// browser-provided name where it is clearly longer or where punctuation was lost.
// Every failure is swallowed so upload and the Files tab remain fail-open.

import { getFileById, renameFileById } from '$lib/apis/files';

export async function repairFilenameIfMangled(
	token: string,
	fileId: string,
	originalName: string
): Promise<void> {
	try {
		const file = await getFileById(token, fileId);
		const storedName = file?.meta?.name;

		if (typeof storedName !== 'string' || storedName === originalName) return;

		const originalIsLonger = originalName.length > storedName.length;
		const lostPunctuation = ['-', '_', '.'].some(
			(character) => originalName.split(character).length > storedName.split(character).length
		);

		if (originalIsLonger || lostPunctuation) {
			await renameFileById(token, fileId, originalName);
		}
	} catch (error) {
		console.warn('repairFilenameIfMangled: could not repair uploaded filename', error);
	}
}
