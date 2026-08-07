"""Brain tab backend: reads folder-scoped memories out of the mem0 OSS server.

Written against the *self-hosted OSS* mem0 REST surface (verified against the
running container's /openapi.json), which differs from the hosted mem0
Platform API in three ways that each silently break the Platform shape:

  * no ``/v2/`` prefix -- the OSS routes are ``/memories`` and
    ``/memories/{memory_id}`` (a ``/v2/...`` call 404s);
  * updates use ``PUT`` with a ``MemoryUpdate`` body (``text``, ``metadata``,
    ``expiration_date``) -- ``PATCH`` 404s;
  * every route requires an ``X-API-Key`` header (the mem0 container's
    ``ADMIN_API_KEY``, i.e. ``MEM0_ADMIN_API_KEY`` in core/.env) -- without it
    the server answers 401.

Server-side metadata filtering is also NOT usable on this build: passing a
``metadata.folder_id`` style filter returns an empty list *silently* (no
error), and passing any filter beyond user_id/agent_id/run_id makes the server
return rows with their metadata stripped. Both failure modes look like "the
folder is empty" rather than "the query was wrong", so we deliberately do the
cheap thing instead: list the user's memories with ``top_k`` and filter on
folder_id/category in Python. The Brain is a personal store in the low
hundreds of rows; correctness beats a query optimisation we cannot trust.

Every handler fails OPEN: on any error the list endpoint returns an empty,
``degraded: True`` payload and the untag endpoint returns ``ok: False`` rather
than raising, so a mem0 outage degrades the Brain tab but never breaks chat.
"""

import logging
import os
from typing import Any, Literal

import aiohttp
from fastapi import APIRouter, Depends, Query
from open_webui.utils.auth import get_verified_user
from pydantic import BaseModel

log = logging.getLogger(__name__)

router = APIRouter()

MEM0_TIMEOUT_SECONDS = 5

# mem0 caps top_k at 1000 (see openapi.json). The Brain is a personal store, so
# one page is expected to cover it; we log if we ever hit the ceiling because
# that is the point at which Python-side filtering stops being complete.
MEM0_LIST_TOP_K = 1000

# The categories the Brain tab groups by. Kept in sync with the query parameter's
# Literal below and with the frontend's BrainCategory union; a row whose stored
# category is missing or outside this set is normalised to 'concept' on read.
BRAIN_CATEGORIES = ('concept', 'entity', 'workstream')


class UntagMemoryForm(BaseModel):
    folder_id: str


class Mem0ResponseError(Exception):
    def __init__(self, status: int):
        self.status = status
        super().__init__(f'mem0 returned {status}')


def _mem0_url() -> str:
    return os.getenv('MEM0_API_URL', 'http://mem0:8000').rstrip('/')


def _mem0_user_id() -> str:
    return os.getenv('MEM0_USER_ID', 'rhys')


def _mem0_headers() -> dict[str, str]:
    """Auth header for the OSS server. Omitted when unset so a keyless local
    mem0 still works; a keyed server answers 401 and we fail open."""
    api_key = os.getenv('MEM0_ADMIN_API_KEY', '').strip()
    return {'X-API-Key': api_key} if api_key else {}


def _metadata(memory: dict[str, Any]) -> dict[str, Any]:
    metadata = memory.get('metadata')
    return metadata if isinstance(metadata, dict) else {}


def _list_results(data: Any) -> list[dict[str, Any]]:
    """GET /memories returns a bare list on some builds and {"results": [...]}
    on others; accept both plus the other keys mem0 has used historically."""
    if isinstance(data, list):
        return [memory for memory in data if isinstance(memory, dict)]
    if not isinstance(data, dict):
        return []

    for key in ('results', 'items', 'memories', 'data'):
        results = data.get(key)
        if isinstance(results, list):
            return [memory for memory in results if isinstance(memory, dict)]
    return []


def _memory_from_response(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        return {}
    for key in ('memory', 'data', 'item'):
        memory = data.get(key)
        if isinstance(memory, dict):
            return memory
    return data


def _memory_category(memory: dict[str, Any]) -> str:
    """Every row must land in exactly one known category.

    Rows written before the category classifier shipped carry no 'category' at
    all, and a row could in principle carry a value we no longer recognise.
    Returning those verbatim (or as None) made them uncountable: the folder
    total included them, but the UI groups by iterating the three known
    categories, so they rendered nowhere and the tab silently displayed fewer
    pages than it claimed to have.

    'concept' is the fallback because the filter's own classifier already
    defaults there, so this agrees with how new rows are written rather than
    inventing a fourth bucket for legacy data. This normalises the read path
    only -- nothing is written back to mem0.
    """
    value = memory.get('category') or _metadata(memory).get('category')
    return value if value in BRAIN_CATEGORIES else 'concept'


def _matches_memory(memory: dict[str, Any], folder_id: str, category: str | None) -> bool:
    if _metadata(memory).get('folder_id') != folder_id:
        return False
    # Compare against the normalised category so a filtered view and the
    # unfiltered list agree about which group a legacy row belongs to.
    return category is None or _memory_category(memory) == category


def _memory_text(memory: dict[str, Any]) -> str:
    return memory.get('text') or memory.get('memory') or memory.get('content') or ''


def _memory_item(memory: dict[str, Any]) -> dict[str, Any]:
    return {
        'id': memory.get('id') or memory.get('memory_id'),
        'text': _memory_text(memory),
        'category': _memory_category(memory),
        'created_at': memory.get('created_at'),
        'updated_at': memory.get('updated_at'),
    }


async def _list_memories(session: aiohttp.ClientSession) -> list[dict[str, Any]]:
    """List the Brain user's memories. Filtering happens in Python -- see the
    module docstring for why server-side metadata filters are unusable here."""
    params = {'user_id': _mem0_user_id(), 'top_k': str(MEM0_LIST_TOP_K)}
    async with session.get(
        f'{_mem0_url()}/memories',
        params=params,
        headers=_mem0_headers(),
    ) as response:
        if response.status < 200 or response.status >= 300:
            raise Mem0ResponseError(response.status)
        memories = _list_results(await response.json())

    if len(memories) >= MEM0_LIST_TOP_K:
        log.warning(
            'metric_mem0_list_truncated top_k=%s -- Brain listing may be incomplete',
            MEM0_LIST_TOP_K,
        )
    return memories


@router.get('/{folder_id}/memories')
async def get_folder_memories(
    folder_id: str,
    category: Literal['concept', 'entity', 'workstream'] | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    user=Depends(get_verified_user),
):
    try:
        timeout = aiohttp.ClientTimeout(total=MEM0_TIMEOUT_SECONDS)
        async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
            memories = await _list_memories(session)

        filtered = [memory for memory in memories if _matches_memory(memory, folder_id, category)]
        start = (page - 1) * page_size
        return {
            'items': [_memory_item(memory) for memory in filtered[start : start + page_size]],
            'total': len(filtered),
            'degraded': False,
        }
    except Exception:
        log.exception('Failed to load Brain memories from mem0')
        return {'items': [], 'total': 0, 'degraded': True}


@router.post('/memory/{memory_id}/untag')
async def untag_memory(
    memory_id: str,
    form_data: UntagMemoryForm,
    user=Depends(get_verified_user),
):
    """Remove a memory from a folder by nulling its folder_id, leaving the fact
    itself in global memory (the one-way window: Global keeps seeing it, the
    project stops). mem0's PUT replaces the whole MemoryUpdate body, so we read
    the row first and send the text back alongside the edited metadata --
    sending metadata alone risks the server treating the text as cleared."""
    try:
        timeout = aiohttp.ClientTimeout(total=MEM0_TIMEOUT_SECONDS)
        async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
            async with session.get(
                f'{_mem0_url()}/memories/{memory_id}',
                headers=_mem0_headers(),
            ) as response:
                if response.status == 404:
                    return {'ok': False, 'not_found': True}
                if response.status < 200 or response.status >= 300:
                    raise Mem0ResponseError(response.status)
                memory = _memory_from_response(await response.json())

            if not isinstance(memory.get('metadata'), dict):
                raise ValueError('mem0 memory response is missing metadata')
            metadata = dict(memory['metadata'])
            metadata['folder_id'] = None

            payload: dict[str, Any] = {'metadata': metadata}
            text = _memory_text(memory)
            if text:
                payload['text'] = text

            async with session.put(
                f'{_mem0_url()}/memories/{memory_id}',
                json=payload,
                headers=_mem0_headers(),
            ) as response:
                if response.status == 404:
                    return {'ok': False, 'not_found': True}
                if response.status < 200 or response.status >= 300:
                    raise Mem0ResponseError(response.status)

        return {'ok': True, 'memory_id': memory_id}
    except Exception:
        log.exception('Failed to untag Brain memory from mem0')
        return {'ok': False, 'degraded': True}
