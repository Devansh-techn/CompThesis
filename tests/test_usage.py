from api import usage


def test_only_people_are_counted():
    assert usage.human("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36")
    for agent in (None, "", "Googlebot/2.1", "curl/8.5", "Mozilla/5.0 HeadlessChrome/131.0", "python-requests/2.32", "WhatsApp link preview"):
        assert not usage.human(agent), agent


def test_nothing_is_sent_without_the_settings(monkeypatch):
    monkeypatch.delenv("COUNT_OFF", raising=False)
    monkeypatch.setattr(usage, "URL", "")
    assert usage.count("open", "tcs") is False
