import pytest

from open_webui.utils import subagents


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
