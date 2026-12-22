from crawler.db import DB


def _headers(monkeypatch, key):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", key)
    return DB().h


def test_legacy_jwt_key_sends_bearer(monkeypatch):
    h = _headers(monkeypatch, "header.payload.sig")
    assert h["apikey"] == "header.payload.sig"
    assert h["Authorization"] == "Bearer header.payload.sig"


def test_new_secret_key_sends_apikey_only(monkeypatch):
    h = _headers(monkeypatch, "sb_secret_dummy")
    assert h["apikey"] == "sb_secret_dummy"
    assert "Authorization" not in h


def test_upsert_drops_duplicate_rows(monkeypatch):
    _headers(monkeypatch, "sb_secret_dummy")
    sent = []

    class Ok:
        def raise_for_status(self):
            pass

    monkeypatch.setattr("crawler.db.requests.post", lambda url, **kw: sent.append(kw["json"]) or Ok())
    row = {"source": "wevity", "source_id": "1", "title": "a"}
    DB().upsert_contests([row, {**row, "title": "b"}, {**row, "source_id": "2"}])
    assert [(r["source_id"], r["title"]) for r in sent[0]] == [("1", "b"), ("2", "a")]
