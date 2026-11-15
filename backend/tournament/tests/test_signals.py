from types import SimpleNamespace

from tournament import signals


def test_broadcast_score_preserves_none_final_score(monkeypatch):
    captured = {}

    class FakeLayer:
        def group_send(self, group, payload):
            captured["group"] = group
            captured["payload"] = payload

    monkeypatch.setattr(signals, "get_channel_layer", lambda: FakeLayer())
    monkeypatch.setattr(signals, "async_to_sync", lambda func: func)

    instance = SimpleNamespace(pk=1, gymnast_id=7, apparatus="Boden", final_score=None)
    signals.broadcast_score(None, instance)

    assert captured["group"] == "rankings"
    assert captured["payload"]["payload"]["final_score"] is None


def test_broadcast_score_swallows_group_send_errors(monkeypatch, caplog):
    class FakeLayer:
        def group_send(self, group, payload):
            raise RuntimeError("boom")

    monkeypatch.setattr(signals, "get_channel_layer", lambda: FakeLayer())
    monkeypatch.setattr(signals, "async_to_sync", lambda func: func)

    instance = SimpleNamespace(pk=1, gymnast_id=7, apparatus="Boden", final_score=1.0)
    with caplog.at_level("ERROR"):
        signals.broadcast_score(None, instance)

    assert "Failed to broadcast rankings.update for Score 1" in caplog.text
