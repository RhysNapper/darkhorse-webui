import asyncio

import pytest

import open_webui.socket.main as socket_main


REQUEST_INFO = {
    'session_id': 'sid-1',
    'user_id': 'user-1',
    'chat_id': 'chat-1',
    'message_id': 'msg-1',
}


@pytest.mark.asyncio
async def test_event_caller_aborts_when_session_disappears(monkeypatch):
    """A page reload drops the session id, so the call must abort instead of hanging."""
    pool = {'sid-1': {'id': 'user-1'}}
    monkeypatch.setattr(socket_main, 'SESSION_POOL', pool)
    monkeypatch.setattr(socket_main, 'SESSION_LIVENESS_POLL_INTERVAL', 0.01)

    never = asyncio.Event()

    async def hang(*args, **kwargs):
        await never.wait()
        return True

    monkeypatch.setattr(socket_main.sio, 'call', hang)

    caller = await socket_main.get_event_call(dict(REQUEST_INFO))

    async def drop_session():
        await asyncio.sleep(0.02)
        pool.pop('sid-1', None)

    asyncio.ensure_future(drop_session())

    result = await asyncio.wait_for(caller({'type': 'plan:confirm'}), timeout=2)

    assert result == {'error': 'Client session disconnected.'}


@pytest.mark.asyncio
async def test_event_caller_survives_a_pool_that_returns_new_objects(monkeypatch):
    """SESSION_POOL may be Redis-backed, so liveness must compare by value not identity."""

    class RedisLikePool(dict):
        def get(self, key, default=None):
            value = super().get(key, default)
            return dict(value) if isinstance(value, dict) else value

    monkeypatch.setattr(socket_main, 'SESSION_POOL', RedisLikePool({'sid-1': {'id': 'user-1'}}))
    monkeypatch.setattr(socket_main, 'SESSION_LIVENESS_POLL_INTERVAL', 0.01)

    async def respond(*args, **kwargs):
        await asyncio.sleep(0.08)
        return True

    monkeypatch.setattr(socket_main.sio, 'call', respond)

    caller = await socket_main.get_event_call(dict(REQUEST_INFO))

    assert await asyncio.wait_for(caller({'type': 'plan:confirm'}), timeout=2) is True


@pytest.mark.asyncio
async def test_event_caller_rejects_a_session_owned_by_another_user(monkeypatch):
    """A live session belonging to someone else must never be targeted."""
    monkeypatch.setattr(socket_main, 'SESSION_POOL', {'sid-1': {'id': 'someone-else'}})

    caller = await socket_main.get_event_call(dict(REQUEST_INFO))

    assert await caller({'type': 'plan:confirm'}) == {'error': 'Client session disconnected.'}
