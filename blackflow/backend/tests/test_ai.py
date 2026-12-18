"""AI 客服「米格鲁」接口测试（全部打桩，不访问真实 DeepSeek）。"""
import io
import json
import urllib.error
import urllib.request

import pytest

import config
import ratelimit
from routes import support


def _sse(obj) -> bytes:
    return ("data: " + json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")


STREAM_OK = [
    _sse({"choices": [{"delta": {"role": "assistant", "content": ""}}]}),
    _sse({"choices": [{"delta": {"reasoning_content": "内部思考不该出现"}}]}),
    _sse({"choices": [{"delta": {"content": "先打开"}}]}),
    _sse({"choices": [{"delta": {"content": "「地图规划」。"}}]}),
    _sse({"choices": [{"delta": {"content": ""}}], "finish_reason": "stop"}),
    b"data: [DONE]\n",
]


class _Resp:
    def __init__(self, lines):
        self._lines = lines
        self.closed = False

    def __iter__(self):
        if callable(self._lines):
            return self._lines()
        return iter(self._lines)

    def close(self):
        self.closed = True


def _install(monkeypatch, lines, captured):
    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        captured["timeout"] = timeout
        r = _Resp(lines)
        captured["resp"] = r
        return r

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)


@pytest.fixture
def ai_key(monkeypatch):
    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "sk-test-123")
    return "sk-test-123"


def test_info_reflects_key(client, monkeypatch):
    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "")
    r = client.get("/api/support/info")
    assert r.status_code == 200 and r.json()["name"] == "米格鲁"
    assert r.json()["available"] is False and r.json()["model"] is None

    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "sk-test-123")
    r = client.get("/api/support/info")
    assert r.json()["available"] is True and r.json()["model"] == config.DEEPSEEK_MODEL


def test_chat_unavailable_without_key(client, monkeypatch):
    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "")
    r = client.post("/api/support/chat", json={"messages": [{"role": "user", "content": "你好"}]})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "AI_UNAVAILABLE"


def test_chat_validation(client, ai_key):
    # 空列表 → pydantic 422
    assert client.post("/api/support/chat", json={"messages": []}).status_code == 422
    # 空白内容 → 400
    r = client.post("/api/support/chat", json={"messages": [{"role": "user", "content": "   "}]})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "EMPTY_MESSAGE"
    # 超长 → 400
    r = client.post("/api/support/chat", json={"messages": [{"role": "user", "content": "字" * 601}]})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "MESSAGE_TOO_LONG"
    # 最后一条是 assistant → 400
    r = client.post("/api/support/chat", json={"messages": [
        {"role": "user", "content": "你好"}, {"role": "assistant", "content": "你好"}]})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "LAST_MUST_BE_USER"
    # 角色不合法 → 422
    r = client.post("/api/support/chat", json={"messages": [{"role": "system", "content": "x"}]})
    assert r.status_code == 422


def test_chat_streams_and_builds_payload(client, ai_key, monkeypatch):
    cap = {}
    _install(monkeypatch, STREAM_OK, cap)
    r = client.post("/api/support/chat", json={
        "messages": [{"role": "user", "content": "怎么规划？"}],
        "page": "planner.html?from=index",
    })
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    assert r.text == "先打开「地图规划」。"
    assert "内部思考" not in r.text
    assert cap["resp"].closed is True
    assert cap["url"] == config.DEEPSEEK_BASE_URL + "/chat/completions"
    assert cap["headers"].get("Authorization") == "Bearer sk-test-123"

    body = cap["body"]
    assert body["model"] == config.DEEPSEEK_MODEL
    assert body["stream"] is True
    assert body["thinking"] == {"type": "disabled"}
    assert body["max_tokens"] == support.MAX_TOKENS

    msgs = body["messages"]
    assert msgs[0]["role"] == "system"
    assert "米格鲁" in msgs[0]["content"]
    assert "planner.html" in msgs[0]["content"]      # 页面上下文带进去了
    assert msgs[1:] == [{"role": "user", "content": "怎么规划？"}]


def test_chat_trims_history_and_sanitizes_page(client, ai_key, monkeypatch):
    cap = {}
    _install(monkeypatch, STREAM_OK, cap)
    history = []
    for i in range(8):
        history.append({"role": "user", "content": f"问{i}"})
        history.append({"role": "assistant", "content": f"答{i}"})
    history.append({"role": "user", "content": "最后"})
    r = client.post("/api/support/chat", json={"messages": history, "page": "../../etc/passwd"})
    assert r.status_code == 200

    sent = cap["body"]["messages"][1:]
    # 17 条里取最近 12 条会以 assistant 开头，再丢掉开头那条 → 11 条，且以 user 开头/结尾
    assert len(sent) == support.MAX_HISTORY - 1
    assert sent[0]["role"] == "user" and sent[-1] == {"role": "user", "content": "最后"}
    assert "当前页面" not in cap["body"]["messages"][0]["content"]


def test_chat_upstream_http_error_returns_502(client, ai_key, monkeypatch):
    def boom(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b'{"error":"bad key"}'))

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    r = client.post("/api/support/chat", json={"messages": [{"role": "user", "content": "你好"}]})
    assert r.status_code == 502
    assert r.json()["detail"]["code"] == "AI_UPSTREAM_ERROR"
    assert "暂时回答不了" in r.json()["detail"]["message"]


def test_chat_upstream_connect_error_returns_502(client, ai_key, monkeypatch):
    def boom(req, timeout=None):
        raise urllib.error.URLError("timed out")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    r = client.post("/api/support/chat", json={"messages": [{"role": "user", "content": "你好"}]})
    assert r.status_code == 502 and r.json()["detail"]["code"] == "AI_UPSTREAM_ERROR"


def test_chat_stream_broken_appends_hint(client, ai_key, monkeypatch):
    cap = {}

    def broken():
        yield _sse({"choices": [{"delta": {"content": "半句"}}]})
        raise ConnectionResetError("reset by peer")

    _install(monkeypatch, broken, cap)
    r = client.post("/api/support/chat", json={"messages": [{"role": "user", "content": "你好"}]})
    assert r.status_code == 200
    assert r.text.startswith("半句") and "信号断了" in r.text
    assert cap["resp"].closed is True


def test_chat_empty_stream_gets_fallback(client, ai_key, monkeypatch):
    cap = {}
    _install(monkeypatch, [b"data: [DONE]\n"], cap)
    r = client.post("/api/support/chat", json={"messages": [{"role": "user", "content": "你好"}]})
    assert r.status_code == 200 and "没组织好回答" in r.text


def test_chat_rate_limited(client, ai_key, monkeypatch):
    monkeypatch.setitem(ratelimit.LIMITS, "ai_chat", (2, 300))
    cap = {}
    _install(monkeypatch, STREAM_OK, cap)
    payload = {"messages": [{"role": "user", "content": "你好"}]}
    assert client.post("/api/support/chat", json=payload).status_code == 200
    assert client.post("/api/support/chat", json=payload).status_code == 200
    r = client.post("/api/support/chat", json=payload)
    assert r.status_code == 429 and r.json()["detail"]["code"] == "RATE_LIMITED"
