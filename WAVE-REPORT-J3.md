# WAVE-REPORT-J3 — File artifact cards

## Built

- Added `write_artifact` in the required `# DARKHORSE:ARTIFACT-START/END` block in `backend/open_webui/tools/builtin.py`.
  - Uses the existing `upload_file_handler` registration path with `process=False`; it does not write to storage directly.
  - Enforces UTF-8 text content at a 5 MiB maximum.
  - Rejects empty names, NUL bytes, `/`, `\\`, and `..` traversal tokens.
  - Infers MIME types for `.md`, `.txt`, `.csv`, `.json`, `.html`, `.py`, `.yaml`, and `.yml`, unless the caller supplies one.
  - Persists via `Chats.add_message_files_by_id_and_message_id`, then emits the unchanged `chat:message:files` event with `type: 'file'`.
  - Uses `display_type: 'doc'` only as an opt-in presentation hint: the transport type remains `file`, so `ResponseMessage` takes the card branch; the full card reads “Document”.
  - Returns a model-facing instruction that the card is already displayed and content must not be pasted into the reply. Registration/emission errors are caught and returned, never raised into the chat turn.
- Registered `write_artifact` under the existing `files` built-in category, `file_upload` model capability, and current-user file-upload permission.
- Added backend coverage for success registration/persistence/emission, path and size rejection, and registration/emission fail-open behavior.
- Added `FileItem` props `downloadable = false` and `displayType = null`.
  - The explicit download control is an anchor with `download`, content-route URL, tooltip `$i18n.t('Download')`, and `stopPropagation`.
  - It uses the existing `Download.svelte` icon. No dependency or icon was added.
  - `ResponseMessage` alone opts artifact cards into the full document card and download control. All other callers retain their baseline props and compact/normal rendering.

## Deliberately not built

- Did not rebuild `FileItem`, the `chat:message:files` transport, the Chat event handler, or socket persistence.
- Did not change generated-image behavior or `<Image>` handling.
- Did not enable downloads on input chips, user-message attachments, channel messages, note attachments, controls, knowledge views, or folder/file views.
- Did not add dependencies, hand-roll disk writes, push a branch, or open a PR.

## Verification

- `python -m py_compile backend/open_webui/tools/builtin.py backend/open_webui/utils/tools.py backend/open_webui/tests/tools/test_write_artifact.py`: passed.
- `git diff --check`: passed.
- Static FileItem compatibility check: passed; found 8 `<FileItem>` call sites, with `downloadable` enabled only at the artifact-aware `ResponseMessage` call site.
- Frontend compile: skipped because `node_modules` is absent. Per contract, no `npm install` was run.
- Backend suite command: `PYTHONPATH=backend pytest -q backend/open_webui/tests`.
  - Result: 0 tests passed, 0 tests failed, 2 collection errors, so no test bodies ran.
  - Sandbox blockers: the pre-existing router test cannot import `aiohttp`; the new tool test cannot import `uvicorn` while importing `open_webui`. The sandbox Python is also 3.14 while this repository declares Python `<3.13`.

## Verified FileItem call sites

1. `src/lib/components/channel/MessageInput.svelte:875` — channel input attachment chip; no download prop.
2. `src/lib/components/channel/Messages/Message.svelte:473` — channel message attachment; no download prop.
3. `src/lib/components/chat/Controls/Controls.svelte:69` — chat controls file list; no download prop.
4. `src/lib/components/chat/MessageInput.svelte:1690` — chat input attachment chip; no download prop.
5. `src/lib/components/chat/Messages/ResponseMessage.svelte:746` — assistant response file card; only call site that sets `downloadable`, and only when `display_type === 'doc'`.
6. `src/lib/components/chat/Messages/UserMessage.svelte:186` — persisted user-message attachment; no download prop.
7. `src/lib/components/chat/Messages/UserMessage.svelte:247` — editable user-message attachment; no download prop.
8. `src/lib/components/notes/NoteEditor.svelte:1314` — note attachment chip; no download prop.

## Contract deviations

None.

## Files outside declared ownership touched

- `backend/open_webui/utils/tools.py` — shared hot file, changed only by adding the one-line `write_artifact` import and dedicated registration append under the existing Files capability/permission guard.
