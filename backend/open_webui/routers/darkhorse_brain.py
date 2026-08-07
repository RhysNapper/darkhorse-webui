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


class UntagMemoryForm(BaseModel):
    folder_id: str


class Mem0ResponseError(Exception):
    def __init__(self, status: int):
        self.status = status
        super().__init__(f'mem0 returned {status}')


def _mem0_url() -> str:
    return os.getenv('MEM0_API_URL', 'http://mem0:8000').rstrip('/')


def _metadata(memory: dict[str, Any]) -> dict[str, Any]:
    metadata = memory.get('metadata')
    return metadata if isinstance(metadata, dict) else {}


def _search_results(data: Any) -> list[dict[str, Any]]:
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


def _matches_memory(memory: dict[str, Any], folder_id: str, category: str | None) -> bool:
    metadata = _metadata(memory)
    if metadata.get('folder_id') != folder_id:
        return False
    return category is None or metadata.get('category') == category


def _memory_item(memory: dict[str, Any]) -> dict[str, Any]:
    metadata = _metadata(memory)
    return {
        'id': memory.get('id') or memory.get('memory_id'),
        'text': memory.get('text') or memory.get('memory') or memory.get('content') or '',
        'category': memory.get('category') or metadata.get('category'),
        'created_at': memory.get('created_at'),
        'updated_at': memory.get('updated_at'),
    }


def _search_payload(folder_id: str, category: str | None) -> dict[str, Any]:
    filters = [{'metadata.folder_id': folder_id}]
    if category is not None:
        filters.append({'metadata.category': category})
    return {'filters': {'AND': filters}}


async def _search_memories(
    session: aiohttp.ClientSession,
    folder_id: str,
    category: str | None,
) -> list[dict[str, Any]]:
    async with session.post(
        f'{_mem0_url()}/v2/memories/search',
        json=_search_payload(folder_id, category),
    ) as response:
        if response.status < 200 or response.status >= 300:
            raise Mem0ResponseError(response.status)
        return _search_results(await response.json())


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
            try:
                memories = await _search_memories(session, folder_id, category)
            except Mem0ResponseError as error:
                if category is None or not 400 <= error.status < 500:
                    raise
                log.warning(
                    'metric_degraded_serverside_filter folder_id=%s category=%s status=%s',
                    folder_id,
                    category,
                    error.status,
                )
                memories = await _search_memories(session, folder_id, None)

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
    try:
        timeout = aiohttp.ClientTimeout(total=MEM0_TIMEOUT_SECONDS)
        async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
            async with session.get(f'{_mem0_url()}/v2/memories/{memory_id}') as response:
                if response.status == 404:
                    return {'ok': False, 'not_found': True}
                if response.status < 200 or response.status >= 300:
                    raise Mem0ResponseError(response.status)
                memory = _memory_from_response(await response.json())

            if not isinstance(memory.get('metadata'), dict):
                raise ValueError('mem0 memory response is missing metadata')
            metadata = dict(memory['metadata'])
            metadata['folder_id'] = None
            async with session.patch(
                f'{_mem0_url()}/v2/memories/{memory_id}',
                json={'metadata': metadata},
            ) as response:
                if response.status == 404:
                    return {'ok': False, 'not_found': True}
                if response.status < 200 or response.status >= 300:
                    raise Mem0ResponseError(response.status)

        return {'ok': True, 'memory_id': memory_id}
    except Exception:
        log.exception('Failed to untag Brain memory from mem0')
        return {'ok': False, 'degraded': True}
