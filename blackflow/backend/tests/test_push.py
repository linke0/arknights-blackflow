"""Server酱 微信推送适配器的单元测试（不发真实网络请求）。"""
import threading
import time
import urllib.parse
import urllib.request

import push


class _FakeResp:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return b'{"code":0,"message":"","data":{"error":"SUCCESS"}}'


def test_disabled_in_test_env_even_with_key(monkeypatch):
    monkeypatch.setenv("BLACKFLOW_SERVERCHAN_KEY", "SCT-DUMMY")
    assert push.ENV == "test"
    assert push.enabled() is False

    calls = []
    monkeypatch.setattr(push, "_send", lambda *a: calls.append(a))
    push.notify("标题", "正文")
    time.sleep(0.05)
    assert calls == []


def test_disabled_without_key(monkeypatch):
    monkeypatch.setattr(push, "ENV", "dev")
    monkeypatch.delenv("BLACKFLOW_SERVERCHAN_KEY", raising=False)
    assert push.enabled() is False


def test_send_builds_serverchan_request(monkeypatch):
    captured = {}

    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["data"] = req.data.decode("utf-8")
        captured["timeout"] = timeout
        return _FakeResp()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    push._send("SCTKEY123", "测试标题", "第一行\n第二行")

    assert captured["url"] == "https://sctapi.ftqq.com/SCTKEY123.send"
    assert captured["method"] == "POST"
    q = urllib.parse.parse_qs(captured["data"])
    assert q["title"] == ["测试标题"]
    assert q["desp"] == ["第一行\n第二行"]
    assert captured["timeout"] == push.TIMEOUT


def test_send_swallows_network_errors(monkeypatch):
    def boom(req, timeout=None):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    push._send("SCTKEY123", "标题", "正文")  # 不抛异常即通过


def test_notify_runs_async_when_enabled(monkeypatch):
    monkeypatch.setattr(push, "ENV", "dev")
    monkeypatch.setenv("BLACKFLOW_SERVERCHAN_KEY", "SCTKEY123")
    done = threading.Event()
    got = []
    monkeypatch.setattr(push, "_send", lambda k, t, d: (got.append((k, t, d)), done.set()))
    push.notify("异步标题", "异步正文")
    assert done.wait(2)
    assert got == [("SCTKEY123", "异步标题", "异步正文")]
