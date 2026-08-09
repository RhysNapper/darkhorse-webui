import json

import pytest

from open_webui.tools import builtin


USER = {
    'id': 'user-1',
    'email': 'user@example.com',
    'name': 'Example User',
    'role': 'user',
    'last_active_at': 1,
    'updated_at': 1,
    'created_at': 1,
}


class UploadedFile:
    def __init__(self, id='file-1', filename='artifact.md'):
        self.id = id
        self.filename = filename

    def model_dump(self):
        return {
            'id': self.id,
            'filename': self.filename,
        }


@pytest.mark.asyncio
async def test_write_artifact_registers_persists_and_emits_file_card(monkeypatch):
    upload_call = {}
    persisted_files = [
        {
            'id': 'file-1',
            'type': 'file',
            'url': 'file-1',
            'name': 'artifact.md',
            'size': 7,
            'content_type': 'text/markdown',
            'display_type': 'doc',
        }
    ]
    events = []

    async def upload_file_handler(request, file, metadata, process, user):
        upload_call.update(
            {
                'request': request,
                'filename': file.filename,
                'content': file.file.read(),
                'content_type': file.content_type,
                'metadata': metadata,
                'process': process,
                'user': user,
            }
        )
        return UploadedFile()

    async def persist(chat_id, message_id, files):
        assert chat_id == 'chat-1'
        assert message_id == 'message-1'
        assert files == persisted_files
        return persisted_files

    async def emit(event):
        events.append(event)

    monkeypatch.setattr(builtin, 'upload_file_handler', upload_file_handler)
    monkeypatch.setattr(builtin, 'is_saved_chat_id', lambda chat_id: chat_id == 'chat-1')
    monkeypatch.setattr(builtin.Chats, 'add_message_files_by_id_and_message_id', persist)

    result = json.loads(
        await builtin.write_artifact(
            filename='artifact.md',
            content='# Hello',
            __request__=object(),
            __user__=USER,
            __chat_id__='chat-1',
            __message_id__='message-1',
            __event_emitter__=emit,
        )
    )

    assert upload_call['filename'] == 'artifact.md'
    assert upload_call['content'] == b'# Hello'
    assert upload_call['content_type'] == 'text/markdown'
    assert upload_call['metadata'] == {'source': 'write_artifact'}
    assert upload_call['process'] is False
    assert upload_call['user'].id == USER['id']
    assert events == [{'type': 'chat:message:files', 'data': {'files': persisted_files}}]
    assert result['status'] == 'success'
    assert 'already visible to the user' in result['message']
    assert result['file']['type'] == 'file'
    assert result['file']['display_type'] == 'doc'


@pytest.mark.asyncio
async def test_write_artifact_rejects_paths_and_oversized_content(monkeypatch):
    async def upload_file_handler(*args, **kwargs):
        raise AssertionError('Rejected artifacts must not be registered.')

    monkeypatch.setattr(builtin, 'upload_file_handler', upload_file_handler)

    traversal = json.loads(
        await builtin.write_artifact(
            filename='../outside.md',
            content='nope',
            __request__=object(),
            __user__=USER,
        )
    )
    oversized = json.loads(
        await builtin.write_artifact(
            filename='large.txt',
            content='x' * (builtin.MAX_ARTIFACT_CONTENT_BYTES + 1),
            __request__=object(),
            __user__=USER,
        )
    )

    assert traversal == {'error': 'Artifact filename must not contain paths or traversal.'}
    assert oversized == {'error': 'Artifact content exceeds the 5 MiB limit.'}


@pytest.mark.asyncio
async def test_write_artifact_fails_open_when_registration_or_emission_fails(monkeypatch):
    async def failed_registration(*args, **kwargs):
        raise RuntimeError('storage unavailable')

    monkeypatch.setattr(builtin, 'upload_file_handler', failed_registration)
    registration_result = json.loads(
        await builtin.write_artifact(
            filename='report.json',
            content='{}',
            __request__=object(),
            __user__=USER,
        )
    )

    async def registered_file(*args, **kwargs):
        return UploadedFile(filename='report.json')

    async def failed_emit(event):
        raise RuntimeError('socket unavailable')

    monkeypatch.setattr(builtin, 'upload_file_handler', registered_file)
    emission_result = json.loads(
        await builtin.write_artifact(
            filename='report.json',
            content='{}',
            __request__=object(),
            __user__=USER,
            __event_emitter__=failed_emit,
        )
    )

    assert registration_result == {'error': 'storage unavailable'}
    assert emission_result == {'error': 'socket unavailable'}
