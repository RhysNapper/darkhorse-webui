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
