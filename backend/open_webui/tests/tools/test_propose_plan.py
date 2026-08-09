import asyncio
import re
import uuid

import pytest

from open_webui.tools import builtin


class FakeChats:
    def __init__(self, message=None):
        self.message = message or {
            'id': 'message-1',
            'role': 'assistant',
            'content': '',
            'meta': {},
        }
        self.upserts = []

    async def get_message_by_id_and_message_id(self, chat_id, message_id):
        return self.message

    async def upsert_message_to_chat_by_id_and_message_id(self, chat_id, message_id, message):
        self.message = message
        self.upserts.append((chat_id, message_id, message))
        return message


@pytest.fixture
def durable_chat(monkeypatch):
    chats = FakeChats()
    monkeypatch.setattr(builtin, 'Chats', chats)
    monkeypatch.setattr(builtin, 'is_saved_chat_id', lambda chat_id: chat_id == 'chat-1')
    return chats


@pytest.mark.asyncio
async def test_propose_plan_approves_and_persists_resolution(durable_chat):
    events = []

    async def event_call(event):
        events.append(event)
        return True

    result = await builtin.propose_plan(
        'Build report',
        '- **Research** Gather sources',
        __event_call__=event_call,
        __chat_id__='chat-1',
        __message_id__='message-1',
    )

    assert result == 'Plan approved. Proceed with the plan now.'
    assert len(events) == 1
    assert events[0]['type'] == 'plan:confirm'
    assert re.fullmatch(r'plan_[0-9a-f]{8}', events[0]['data']['id'])
    assert events[0]['data']['title'] == 'Build report'
    assert events[0]['data']['body'] == '- **Research** Gather sources'
    assert events[0]['data']['action'] == 'Approve'
    assert events[0]['data']['deny_action'] == 'Modify'

    approval = durable_chat.message['meta']['darkhorse']['plan_approval']
    assert approval['chat_id'] == 'chat-1'
    assert approval['message_id'] == 'message-1'
    assert approval['resolved'] is True
    assert approval['approved'] is True
    assert approval['outcome'] == 'approved'
    assert len(durable_chat.upserts) == 2


@pytest.mark.asyncio
async def test_propose_plan_denial_requires_plain_text_revision_request(durable_chat):
    async def event_call(event):
        return False

    result = await builtin.propose_plan(
        'Build report',
        '- **Research** Gather sources',
        __event_call__=event_call,
        __chat_id__='chat-1',
        __message_id__='message-1',
    )

    assert 'Ask the user in plain text' in result
    assert 'call propose_plan again with a revised plan' in result
    assert 'Do not edit the existing plan in this turn' in result

    approval = durable_chat.message['meta']['darkhorse']['plan_approval']
    assert approval['resolved'] is True
    assert approval['approved'] is False
    assert approval['outcome'] == 'denied'


@pytest.mark.asyncio
async def test_propose_plan_event_error_fails_open(durable_chat):
    async def event_call(event):
        return {'error': 'Client session disconnected.'}

    result = await builtin.propose_plan(
        'Build report',
        '- **Research** Gather sources',
        __event_call__=event_call,
        __chat_id__='chat-1',
        __message_id__='message-1',
    )

    assert result == 'Plan approval is unavailable. Proceed with the plan without waiting for approval.'
    approval = durable_chat.message['meta']['darkhorse']['plan_approval']
    assert approval['resolved'] is True
    assert approval['approved'] is None
    assert approval['outcome'] == 'error'


@pytest.mark.asyncio
async def test_propose_plan_timeout_fails_open(durable_chat, monkeypatch):
    async def never_returns(event):
        await asyncio.Event().wait()

    monkeypatch.setattr(builtin, 'WEBSOCKET_EVENT_CALLER_TIMEOUT', 0.01)

    result = await builtin.propose_plan(
        'Build report',
        '- **Research** Gather sources',
        __event_call__=never_returns,
        __chat_id__='chat-1',
        __message_id__='message-1',
    )

    assert result == 'Plan approval timed out. Proceed with the plan without waiting for approval.'
    approval = durable_chat.message['meta']['darkhorse']['plan_approval']
    assert approval['resolved'] is True
    assert approval['outcome'] == 'timeout'


@pytest.mark.asyncio
async def test_propose_plan_without_event_call_has_no_persistence_side_effect(durable_chat):
    result = await builtin.propose_plan(
        'Build report',
        '- **Research** Gather sources',
        __event_call__=None,
        __chat_id__='chat-1',
        __message_id__='message-1',
    )

    assert result == 'Plan approval is unavailable. Proceed with the plan without waiting for approval.'
    assert durable_chat.upserts == []
    assert durable_chat.message['meta'] == {}


@pytest.mark.asyncio
async def test_propose_plan_does_not_overwrite_an_already_resolved_matching_id(durable_chat, monkeypatch):
    class FixedUUID:
        hex = 'deadbeef000000000000000000000000'

    durable_chat.message['meta'] = {
        'darkhorse': {
            'plan_approval': {
                'id': 'plan_deadbeef',
                'title': 'Original plan',
                'body': '- **Original** Keep this resolution',
                'resolved': True,
                'approved': False,
                'outcome': 'denied',
            }
        }
    }
    original_approval = durable_chat.message['meta']['darkhorse']['plan_approval'].copy()
    monkeypatch.setattr(uuid, 'uuid4', lambda: FixedUUID())

    async def event_call(event):
        return True

    result = await builtin.propose_plan(
        'Replacement plan',
        '- **Replacement** Must not overwrite',
        __event_call__=event_call,
        __chat_id__='chat-1',
        __message_id__='message-1',
    )

    assert result == 'Plan approved. Proceed with the plan now.'
    assert durable_chat.message['meta']['darkhorse']['plan_approval'] == original_approval
    assert durable_chat.upserts == []
