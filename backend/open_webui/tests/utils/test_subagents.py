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
