"""
    @Author: JH9
    @Time: 2026/12/8
    @Desc: 
"""
import pytest
from httpx import ASGITransport, AsyncClient

import app.services.rag_service as rag_service
from app.db.session import get_db
from app.main import app
from app.services.retrieval import Hit


@pytest.fixture
async def client():
    app.dependency_overrides[get_db] = lambda: None      # 不连数据库
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


def _hit() -> Hit:
    return Hit(1, 1, "day02", 3, "HAVING 在 GROUP BY 之后执行", 0.31)


async def test_chat_ok(client, monkeypatch):
    async def fake_search(db, query, top_k=4, max_distance=0.5):
        return [_hit()]

    async def fake_chat(messages, **kwargs):
        return "HAVING 在分组之后执行 [1]"

    monkeypatch.setattr(rag_service, "search", fake_search)
    monkeypatch.setattr(rag_service.llm_client, "chat", fake_chat)

    resp = await client.post("/api/v1/chat", json={"question": "HAVING 是什么"})
    assert resp.status_code == 200
    data = resp.json()
    assert "[1]" in data["answer"]
    assert data["sources"][0]["index"] == 1
    assert data["sources"][0]["doc_title"] == "day02"


async def test_chat_refuses_when_no_hits(client, monkeypatch):
    async def empty_search(db, query, top_k=4, max_distance=0.5):
        return []

    monkeypatch.setattr(rag_service, "search", empty_search)

    resp = await client.post("/api/v1/chat", json={"question": "今天天气怎么样"})
    data = resp.json()
    assert resp.status_code == 200
    assert "未提及" in data["answer"]
    assert data["sources"] == []


async def test_chat_rejects_empty_question(client):
    resp = await client.post("/api/v1/chat", json={"question": ""})
    assert resp.status_code == 422          # Pydantic min_length=1 挡住


async def test_stream_emits_sources_then_done(client, monkeypatch):
    async def fake_search(db, query, top_k=4, max_distance=0.5):
        return [_hit()]

    async def fake_stream(messages, **kwargs):
        for piece in ["HAVING", " 在分组后", " 执行 [1]"]:
            yield piece

    monkeypatch.setattr(rag_service, "search", fake_search)
    monkeypatch.setattr(rag_service.llm_client, "stream", fake_stream)

    resp = await client.post("/api/v1/chat/stream", json={"question": "HAVING 是什么"})
    assert resp.status_code == 200
    body = resp.text
    assert "event: sources" in body        # 第一帧是引用
    assert "event: token" in body
    assert "event: done" in body
    # sources 必须出现在 token 之前
    assert body.index("event: sources") < body.index("event: token")