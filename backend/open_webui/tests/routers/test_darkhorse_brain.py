import aiohttp
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from open_webui.routers import darkhorse_brain


class MockResponse:
    def __init__(self, status, payload=None):
        self.status = status
        self.payload = payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def json(self):
        return self.payload


class MockSession:
    def __init__(self, client):
        self.client = client

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    def get(self, url, **kwargs):
        return self.client.request('GET', url, **kwargs)

    def post(self, url, **kwargs):
        return self.client.request('POST', url, **kwargs)

    def patch(self, url, **kwargs):
        return self.client.request('PATCH', url, **kwargs)


class MockMem0Client:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.session_options = []

    def __call__(self, **kwargs):
        self.session_options.append(kwargs)
        return MockSession(self)

    def request(self, method, url, **kwargs):
        self.calls.append({'method': method, 'url': url, **kwargs})
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        status, payload = response
        return MockResponse(status, payload)


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(darkhorse_brain.router, prefix='/api/v1/darkhorse/brain')
    app.dependency_overrides[darkhorse_brain.get_verified_user] = lambda: {'id': 'user-1'}
    return TestClient(app)


def install_mem0(monkeypatch, responses):
    mock_mem0 = MockMem0Client(responses)
    monkeypatch.setattr(darkhorse_brain.aiohttp, 'ClientSession', mock_mem0)
    return mock_mem0


def memory(memory_id, category):
    return {
        'id': memory_id,
        'memory': f'{memory_id} text',
        'metadata': {'folder_id': 'p1-verify', 'category': category},
        'created_at': '2026-08-07T08:00:00Z',
        'updated_at': '2026-08-07T09:00:00Z',
    }


def test_get_memories_returns_contract_shape(client, monkeypatch):
    mock_mem0 = install_mem0(
        monkeypatch,
        [
            (
                200,
                {'results': [memory('mem-1', 'concept'), memory('mem-2', 'entity')]},
            )
        ],
    )

    response = client.get('/api/v1/darkhorse/brain/p1-verify/memories')

    assert response.status_code == 200
    assert response.json() == {
        'items': [
            {
                'id': 'mem-1',
                'text': 'mem-1 text',
                'category': 'concept',
                'created_at': '2026-08-07T08:00:00Z',
                'updated_at': '2026-08-07T09:00:00Z',
            },
            {
                'id': 'mem-2',
                'text': 'mem-2 text',
                'category': 'entity',
                'created_at': '2026-08-07T08:00:00Z',
                'updated_at': '2026-08-07T09:00:00Z',
            },
        ],
        'total': 2,
        'degraded': False,
    }
    assert mock_mem0.calls[0]['json'] == {'filters': {'AND': [{'metadata.folder_id': 'p1-verify'}]}}


def test_get_memories_category_filter_narrows_results(client, monkeypatch):
    install_mem0(
        monkeypatch,
        [
            (
                200,
                {'results': [memory('mem-1', 'concept'), memory('mem-2', 'entity')]},
            )
        ],
    )

    response = client.get('/api/v1/darkhorse/brain/p1-verify/memories?category=concept')

    assert response.status_code == 200
    assert response.json() == {
        'items': [
            {
                'id': 'mem-1',
                'text': 'mem-1 text',
                'category': 'concept',
                'created_at': '2026-08-07T08:00:00Z',
                'updated_at': '2026-08-07T09:00:00Z',
            }
        ],
        'total': 1,
        'degraded': False,
    }


def test_get_memories_degrades_when_mem0_is_down(client, monkeypatch):
    install_mem0(monkeypatch, [aiohttp.ClientConnectionError('mem0 unavailable')])

    response = client.get('/api/v1/darkhorse/brain/p1-verify/memories')

    assert response.status_code == 200
    assert response.json() == {'items': [], 'total': 0, 'degraded': True}


def test_untag_memory_preserves_metadata_and_clears_folder_id(client, monkeypatch):
    mock_mem0 = install_mem0(
        monkeypatch,
        [
            (
                200,
                {
                    'id': 'mem-1',
                    'metadata': {
                        'folder_id': 'p1-verify',
                        'scope': 'project',
                        'category': 'concept',
                        'source': 'chat',
                    },
                },
            ),
            (200, {'id': 'mem-1'}),
        ],
    )

    response = client.post(
        '/api/v1/darkhorse/brain/memory/mem-1/untag',
        json={'folder_id': 'p1-verify'},
    )

    assert response.status_code == 200
    assert response.json() == {'ok': True, 'memory_id': 'mem-1'}
    assert mock_mem0.calls[1] == {
        'method': 'PATCH',
        'url': 'http://mem0:8000/v2/memories/mem-1',
        'json': {
            'metadata': {
                'folder_id': None,
                'scope': 'project',
                'category': 'concept',
                'source': 'chat',
            }
        },
    }


def test_untag_memory_degrades_when_mem0_is_down(client, monkeypatch):
    install_mem0(monkeypatch, [aiohttp.ClientConnectionError('mem0 unavailable')])

    response = client.post(
        '/api/v1/darkhorse/brain/memory/mem-1/untag',
        json={'folder_id': 'p1-verify'},
    )

    assert response.status_code == 200
    assert response.json() == {'ok': False, 'degraded': True}


def test_untag_memory_returns_not_found_for_mem0_404(client, monkeypatch):
    install_mem0(monkeypatch, [(404, {'detail': 'not found'})])

    response = client.post(
        '/api/v1/darkhorse/brain/memory/missing/untag',
        json={'folder_id': 'p1-verify'},
    )

    assert response.status_code == 200
    assert response.json() == {'ok': False, 'not_found': True}
