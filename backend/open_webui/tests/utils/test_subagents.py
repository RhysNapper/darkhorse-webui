import asyncio

import pytest

from open_webui.utils import subagents


def test_subagent_status_payload_matches_the_panel_contract():
    payload = subagents._subagent_status_payload(
        {
            'delegation_id': 'deleg_test',
            'parent_message_id': 'parent_message',
            'name': 'Inspect the panel',
            'activity': 'Checking ShellCheck',
            'started_at': 1754700000.0,
            'ended_at': None,
            'outcome': None,
        }
    )

    assert payload == {
        'delegation_id': 'deleg_test',
        'parent_message_id': 'parent_message',
        'name': 'Inspect the panel',
        'activity': 'Checking ShellCheck',
        'started_at': 1754700000.0,
        'ended_at': None,
        'outcome': None,
    }
    assert 'status' not in payload


def test_child_event_activity_prefers_status_and_tool_call_phase_text():
    assert (
        subagents._child_event_activity({'type': 'status', 'data': {'description': 'Checking ShellCheck'}})
        == 'Checking ShellCheck'
    )
    assert (
        subagents._child_event_activity(
            {
                'type': 'chat:completion',
                'data': {'tool_calls': [{'function': {'name': 'execute_command'}}]},
            }
        )
        == 'Calling execute_command'
    )


@pytest.mark.asyncio
async def test_parent_subagent_status_uses_durable_status_event():
    events = []

    async def event_emitter(event):
        events.append(event)

    await subagents._emit_parent_subagent_status(
        event_emitter,
        'deleg_test',
        'Background sub-agent dispatched: inspect tests',
        done=False,
    )

    assert events == [
        {
            'type': 'status',
            'data': {
                'description': 'Background sub-agent dispatched: inspect tests',
                'done': False,
                'delegation_id': 'deleg_test',
            },
        }
    ]


@pytest.mark.asyncio
async def test_parent_subagent_status_failure_is_fail_open(caplog):
    async def broken_event_emitter(event):
        raise RuntimeError('socket unavailable')

    await subagents._emit_parent_subagent_status(
        broken_event_emitter,
        'deleg_test',
        'Background sub-agent completed: inspect tests',
        done=True,
    )

    assert 'Unable to emit parent subagent status for deleg_test' in caplog.text


@pytest.mark.asyncio
async def test_tee_subagent_event_emitter_keeps_child_event_running_when_forwarding_fails():
    emitted = []

    async def child_event_emitter(event):
        emitted.append(event)

    def broken_forwarder(event):
        raise RuntimeError('parent disconnected')

    event = {'type': 'status', 'data': {'description': 'Running'}}
    await subagents.tee_subagent_event_emitter(child_event_emitter, broken_forwarder)(event)

    assert emitted == [event]


@pytest.mark.asyncio
async def test_finish_delegation_awaits_terminal_snapshot_before_returning():
    events = []
    persisted = asyncio.Event()

    async def event_emitter(event):
        events.append(event)
        if event['type'] == 'status':
            persisted.set()

    subagents._active_delegations['deleg_test'] = {
        'delegation_id': 'deleg_test',
        'parent_message_id': 'parent_message',
        'name': 'Inspect the panel',
        'activity': 'Running',
        'started_at': 1754700000.0,
        'ended_at': None,
        'outcome': None,
        'event_emitter': event_emitter,
    }

    await subagents._finish_delegation('deleg_test', 'success', 'Completed')

    assert persisted.is_set()
    terminal_snapshot = events[-1]['data']['subagent_status']
    assert terminal_snapshot == {
        'delegation_id': 'deleg_test',
        'parent_message_id': 'parent_message',
        'name': 'Inspect the panel',
        'activity': 'Completed',
        'started_at': 1754700000.0,
        'ended_at': terminal_snapshot['ended_at'],
        'outcome': 'success',
    }
    assert 'deleg_test' not in subagents._active_delegations


@pytest.mark.asyncio
async def test_finish_delegation_waits_for_activity_snapshot_before_terminal_snapshot():
    events = []
    activity_started = asyncio.Event()
    release_activity = asyncio.Event()

    async def event_emitter(event):
        events.append(event)
        snapshot = event['data'].get('subagent_status')
        if snapshot and snapshot['activity'] == 'Calling execute_command':
            activity_started.set()
            await release_activity.wait()

    subagents._active_delegations['deleg_test'] = {
        'delegation_id': 'deleg_test',
        'parent_message_id': 'parent_message',
        'name': 'Inspect the panel',
        'activity': 'Calling execute_command',
        'started_at': 1754700000.0,
        'ended_at': None,
        'outcome': None,
        'event_emitter': event_emitter,
    }
    subagents._schedule_subagent_status_snapshot('deleg_test')
    await activity_started.wait()

    finish_task = asyncio.create_task(subagents._finish_delegation('deleg_test', 'success', 'Completed'))
    await asyncio.sleep(0)
    assert not finish_task.done()

    release_activity.set()
    await finish_task

    snapshots = [event['data']['subagent_status'] for event in events if event['type'] == 'status']
    assert [snapshot['activity'] for snapshot in snapshots] == ['Calling execute_command', 'Completed']


@pytest.mark.asyncio
async def test_background_timeout_settles_as_a_visible_error():
    async def run_reserved():
        await asyncio.Event().wait()

    result, cancelled, activity = await subagents._run_background_with_timeout(run_reserved, 0.01)

    assert result == {
        'status': 'error',
        'summary': '',
        'error': 'Sub-agent timed out after 0.01 seconds.',
    }
    assert cancelled is False
    assert activity == 'Timed out after 0.01s'


@pytest.mark.asyncio
async def test_finish_delegation_status_persistence_failure_is_fail_open(caplog):
    async def broken_event_emitter(event):
        raise RuntimeError('socket unavailable')

    subagents._active_delegations['deleg_test'] = {
        'delegation_id': 'deleg_test',
        'parent_message_id': 'parent_message',
        'name': 'Inspect the panel',
        'activity': 'Running',
        'started_at': 1754700000.0,
        'ended_at': None,
        'outcome': None,
        'event_emitter': broken_event_emitter,
    }

    await subagents._finish_delegation('deleg_test', 'error', 'Failed')

    assert 'Unable to forward subagent status for deleg_test' in caplog.text
    assert 'deleg_test' not in subagents._active_delegations


@pytest.mark.asyncio
async def test_concurrent_snapshots_for_one_parent_message_do_not_interleave():
    """Two siblings settling at once must not overlap the read-modify-write."""
    order = []

    async def slow_event_emitter(event):
        delegation_id = (event.get('data') or {}).get('delegation_id') or (
            (event.get('data') or {}).get('subagent_status') or {}
        ).get('delegation_id')
        order.append(f'enter:{delegation_id}')
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        order.append(f'exit:{delegation_id}')

    def snapshot(delegation_id):
        return {
            'delegation_id': delegation_id,
            'parent_message_id': 'parent_message',
            'name': delegation_id,
            'activity': 'Dispatched',
            'started_at': 1754700000.0,
            'ended_at': None,
            'outcome': None,
        }

    subagents._status_locks.pop('parent_message', None)
    await asyncio.gather(
        subagents._emit_subagent_status_snapshot(slow_event_emitter, snapshot('deleg_a')),
        subagents._emit_subagent_status_snapshot(slow_event_emitter, snapshot('deleg_b')),
    )

    # Every enter is immediately followed by its own exit -- no interleaving.
    for index in range(0, len(order), 2):
        assert order[index].split(':')[1] == order[index + 1].split(':')[1]
    assert order.count('enter:deleg_a') == 2
    assert order.count('enter:deleg_b') == 2
    subagents._status_locks.pop('parent_message', None)


@pytest.mark.asyncio
async def test_snapshots_for_different_parent_messages_run_concurrently():
    entered = []
    release = asyncio.Event()

    async def blocking_event_emitter(event):
        entered.append(1)
        if len(entered) < 2:
            await release.wait()
        else:
            release.set()

    def snapshot(delegation_id, parent_message_id):
        return {
            'delegation_id': delegation_id,
            'parent_message_id': parent_message_id,
            'name': delegation_id,
            'activity': 'Dispatched',
            'started_at': 1754700000.0,
            'ended_at': None,
            'outcome': None,
        }

    await asyncio.wait_for(
        asyncio.gather(
            subagents._emit_subagent_status_snapshot(blocking_event_emitter, snapshot('deleg_a', 'parent_a')),
            subagents._emit_subagent_status_snapshot(blocking_event_emitter, snapshot('deleg_b', 'parent_b')),
        ),
        timeout=2,
    )

    subagents._status_locks.pop('parent_a', None)
    subagents._status_locks.pop('parent_b', None)


def test_outstanding_summary_reports_zero_when_every_sibling_settled():
    line = subagents._outstanding_summary_line('chat_none', 'message_none')

    assert 'Outstanding background sub-agents from this turn: 0.' in line
    assert 'still waiting' in line


def test_outstanding_summary_names_the_siblings_still_running():
    subagents._active_delegations['deleg_still_running'] = {
        'delegation_id': 'deleg_still_running',
        'parent_chat_id': 'chat_x',
        'parent_message_id': 'message_x',
        'name': 'Research DN100 grades',
        'activity': 'Dispatched',
        'started_at': 1754700000.0,
        'ended_at': None,
        'outcome': None,
    }
    try:
        line = subagents._outstanding_summary_line('chat_x', 'message_x')
        assert line == ('Outstanding background sub-agents from this turn: 1 (Research DN100 grades).')
        # A sibling on another turn must not leak into this count.
        assert '0.' in subagents._outstanding_summary_line('chat_x', 'other_message')
    finally:
        subagents._active_delegations.pop('deleg_still_running', None)


@pytest.mark.asyncio
async def test_finish_delegation_releases_the_parent_status_lock():
    async def event_emitter(event):
        return None

    subagents._active_delegations['deleg_lock'] = {
        'delegation_id': 'deleg_lock',
        'parent_chat_id': 'chat_lock',
        'parent_message_id': 'message_lock',
        'name': 'Inspect the panel',
        'activity': 'Running',
        'started_at': 1754700000.0,
        'ended_at': None,
        'outcome': None,
        'event_emitter': event_emitter,
    }

    await subagents._finish_delegation('deleg_lock', 'success', 'Completed')

    assert 'message_lock' not in subagents._status_locks


@pytest.mark.asyncio
async def test_status_lock_is_retained_while_a_sibling_is_still_running():
    async def event_emitter(event):
        return None

    for delegation_id in ('deleg_first', 'deleg_second'):
        subagents._active_delegations[delegation_id] = {
            'delegation_id': delegation_id,
            'parent_chat_id': 'chat_shared',
            'parent_message_id': 'message_shared',
            'name': delegation_id,
            'activity': 'Running',
            'started_at': 1754700000.0,
            'ended_at': None,
            'outcome': None,
            'event_emitter': event_emitter,
        }

    try:
        await subagents._finish_delegation('deleg_first', 'success', 'Completed')
        assert 'message_shared' in subagents._status_locks
        await subagents._finish_delegation('deleg_second', 'success', 'Completed')
        assert 'message_shared' not in subagents._status_locks
    finally:
        subagents._active_delegations.pop('deleg_first', None)
        subagents._active_delegations.pop('deleg_second', None)
        subagents._status_locks.pop('message_shared', None)
