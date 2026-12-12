import io

import pytest

from piano import net
from piano.net import USER_AGENT, Http


def make(tmp_path, fetched):
    t = {"now": 0.0}
    slept = []

    def fetch(url):
        fetched.append(url)
        return url.encode()

    def sleep(s):
        slept.append(s)
        t["now"] += s

    http = Http(
        tmp_path, min_interval=1.0, fetch=fetch, clock=lambda: t["now"], sleep=sleep
    )
    return http, slept


def test_rate_limits_consecutive_fetches(tmp_path):
    fetched = []
    http, slept = make(tmp_path, fetched)
    http.get("https://a/1")
    http.get("https://a/2")
    assert fetched == ["https://a/1", "https://a/2"]
    assert slept == [1.0]


def test_cache_hit_skips_network(tmp_path):
    fetched = []
    http, _ = make(tmp_path, fetched)
    assert http.get("https://a/1", max_age=3600) == b"https://a/1"
    assert http.get("https://a/1", max_age=3600) == b"https://a/1"
    assert fetched == ["https://a/1"]


def test_user_agent_has_no_personal_details():
    assert "@" not in USER_AGENT
    assert USER_AGENT.startswith("piano-sheet-scraper/")


def test_cache_write_leaves_no_temp_files(tmp_path):
    http, _ = make(tmp_path, [])
    http.get("https://a/1", max_age=3600)
    assert len(list(tmp_path.iterdir())) == 1


def test_urlopen_rejects_oversized_body(monkeypatch):
    class Resp(io.BytesIO):
        pass

    monkeypatch.setattr(net, "MAX_BYTES", 4)
    monkeypatch.setattr(
        net.urllib.request, "urlopen", lambda req, timeout: Resp(b"12345")
    )
    with pytest.raises(ValueError, match="too large"):
        net._urlopen("https://a/1")
