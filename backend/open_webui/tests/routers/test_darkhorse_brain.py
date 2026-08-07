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

    def put(self, url, **kwargs):
        return self.client.request('PUT', url, **kwargs)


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


@pytest.fixture(autouse=True)
def mem0_env(monkeypatch):
    """The OSS mem0 server requires X-API-Key on every route; the router reads
    it (and the Brain user_id) from the environment at call time."""
    monkeypatch.setenv('MEM0_ADMIN_API_KEY', 'test-key')
    monkeypatch.setenv('MEM0_USER_ID', 'rhys')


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
    # OSS mem0: plain /memories (no /v2), listed by user_id, authenticated.
    # Folder/category filtering is done in Python -- server-side metadata
    # filters silently return [] on this build.
    assert mock_mem0.calls[0]['method'] == 'GET'
    assert mock_mem0.calls[0]['url'] == 'http://mem0:8000/memories'
    assert mock_mem0.calls[0]['params'] == {'user_id': 'rhys', 'top_k': '1000'}
    assert mock_mem0.calls[0]['headers'] == {'X-API-Key': 'test-key'}


def test_get_memories_excludes_other_folders_and_untagged(client, monkeypatch):
    """The listing is unfiltered server-side, so the Python filter is the only
    thing keeping global (folder_id=None) and other-project rows out of a
    Brain tab. This is the P10 one-way window."""
    other = memory('mem-other', 'concept')
    other['metadata'] = {'folder_id': 'other-project', 'category': 'concept'}
    global_row = memory('mem-global', 'concept')
    global_row['metadata'] = {'folder_id': None, 'scope': 'global', 'category': 'concept'}
    no_meta = {'id': 'mem-bare', 'memory': 'bare text'}

    install_mem0(
        monkeypatch,
        [(200, {'results': [memory('mem-1', 'concept'), other, global_row, no_meta]})],
    )

    response = client.get('/api/v1/darkhorse/brain/p1-verify/memories')

    body = response.json()
    assert [item['id'] for item in body['items']] == ['mem-1']
    assert body['total'] == 1


def test_get_memories_accepts_bare_list_response(client, monkeypatch):
    install_mem0(monkeypatch, [(200, [memory('mem-1', 'concept')])])

    response = client.get('/api/v1/darkhorse/brain/p1-verify/memories')

    assert [item['id'] for item in response.json()['items']] == ['mem-1']


def test_get_memories_paginates(client, monkeypatch):
    rows = [memory(f'mem-{n}', 'concept') for n in range(5)]
    install_mem0(monkeypatch, [(200, {'results': rows})])

    response = client.get(
        '/api/v1/darkhorse/brain/p1-verify/memories?page=2&page_size=2'
    )

    body = response.json()
    assert [item['id'] for item in body['items']] == ['mem-2', 'mem-3']
    assert body['total'] == 5


def test_get_memories_degrades_on_mem0_401(client, monkeypatch):
    """A missing/wrong X-API-Key must degrade, not raise -- fail open."""
    install_mem0(monkeypatch, [(401, {'detail': 'unauthorized'})])

    response = client.get('/api/v1/darkhorse/brain/p1-verify/memories')

    assert response.json() == {'items': [], 'total': 0, 'degraded': True}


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


def test_get_memories_normalises_missing_category(client, monkeypatch):
    """Rows written before the classifier shipped carry no category. They used to
    serialize as null, which counted toward the folder total but matched none of
    the three groups the UI iterates -- so the tab claimed more pages than it
    drew. They must read as 'concept'."""
    legacy = memory('mem-legacy', 'concept')
    legacy['metadata'] = {'folder_id': 'p1-verify'}

    install_mem0(monkeypatch, [(200, {'results': [legacy]})])

    body = client.get('/api/v1/darkhorse/brain/p1-verify/memories').json()

    assert [item['category'] for item in body['items']] == ['concept']


def test_get_memories_normalises_unknown_category(client, monkeypatch):
    unknown = memory('mem-weird', 'concept')
    unknown['metadata'] = {'folder_id': 'p1-verify', 'category': 'sandwich'}

    install_mem0(monkeypatch, [(200, {'results': [unknown]})])

    body = client.get('/api/v1/darkhorse/brain/p1-verify/memories').json()

    assert [item['category'] for item in body['items']] == ['concept']


def test_get_memories_category_filter_includes_normalised_rows(client, monkeypatch):
    """The filtered view and the unfiltered list must agree about which group a
    legacy row belongs to, or selecting Concepts would hide a row that the All
    view files under Concepts."""
    legacy = memory('mem-legacy', 'concept')
    legacy['metadata'] = {'folder_id': 'p1-verify'}
    entity = memory('mem-entity', 'entity')

    install_mem0(monkeypatch, [(200, {'results': [legacy, entity]})])

    body = client.get(
        '/api/v1/darkhorse/brain/p1-verify/memories?category=concept'
    ).json()

    assert [item['id'] for item in body['items']] == ['mem-legacy']
    assert body['total'] == 1


def test_get_memories_total_equals_sum_of_category_groups(client, monkeypatch):
    """The defect this guards: total counted 5 while the UI drew 4."""
    legacy = memory('mem-legacy', 'concept')
    legacy['metadata'] = {'folder_id': 'p1-verify'}
    rows = [
        memory('mem-1', 'concept'),
        memory('mem-2', 'entity'),
        memory('mem-3', 'workstream'),
        legacy,
    ]

    install_mem0(monkeypatch, [(200, {'results': rows})])

    body = client.get('/api/v1/darkhorse/brain/p1-verify/memories').json()

    grouped = sum(
        1
        for item in body['items']
        if item['category'] in ('concept', 'entity', 'workstream')
    )
    assert grouped == body['total'] == 4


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
                    'memory': 'mem-1 text',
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
    # OSS mem0 updates are PUT /memories/{id} with a MemoryUpdate body; PATCH
    # and /v2/ both 404. Text is resent because PUT replaces the body.
    assert mock_mem0.calls[0]['method'] == 'GET'
    assert mock_mem0.calls[0]['url'] == 'http://mem0:8000/memories/mem-1'
    assert mock_mem0.calls[1] == {
        'method': 'PUT',
        'url': 'http://mem0:8000/memories/mem-1',
        'headers': {'X-API-Key': 'test-key'},
        'json': {
            'metadata': {
                'folder_id': None,
                'scope': 'project',
                'category': 'concept',
                'source': 'chat',
            },
            'text': 'mem-1 text',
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
