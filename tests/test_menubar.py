from types import SimpleNamespace
from tink_agent import setup_checks
from tink_agent.menubar import TinkAgentApp


def _fake_app(capture):
    calls = []
    cfg = SimpleNamespace(device_name="USB Audio Device",
                          save=lambda: calls.append("save"))
    app = SimpleNamespace(
        config=cfg,
        capture=capture,
        stop_listening=lambda _: calls.append("stop"),
        start_listening=lambda _: calls.append("start"),
    )
    return app, calls


def test_set_device_name_persists_and_restarts_when_running():
    app, calls = _fake_app(SimpleNamespace(is_running=True))
    TinkAgentApp.set_device_name(app, "Built-in Microphone")
    assert app.config.device_name == "Built-in Microphone"
    assert calls == ["save", "stop", "start"]


def test_set_device_name_persists_without_restart_when_stopped():
    app, calls = _fake_app(None)
    TinkAgentApp.set_device_name(app, "Built-in Microphone")
    assert app.config.device_name == "Built-in Microphone"
    assert calls == ["save"]


def test_set_device_name_no_restart_when_capture_idle():
    app, calls = _fake_app(SimpleNamespace(is_running=False))
    TinkAgentApp.set_device_name(app, "Built-in Microphone")
    assert app.config.device_name == "Built-in Microphone"
    assert calls == ["save"]


def test_set_slot_action_persists_and_updates_live_router():
    calls = []
    cfg = SimpleNamespace(slot_actions={1: "enter"},
                          save=lambda: calls.append("save"))
    router = SimpleNamespace(slot_actions={1: "enter"})
    app = SimpleNamespace(config=cfg, engine=SimpleNamespace(router=router))

    TinkAgentApp.set_slot_action(app, 1, "type:continue")

    assert cfg.slot_actions[1] == "type:continue"   # persisted to config
    assert router.slot_actions[1] == "type:continue" # applied without restart
    assert calls == ["save"]


def test_set_slot_action_coerces_slot_to_int():
    cfg = SimpleNamespace(slot_actions={}, save=lambda: None)
    router = SimpleNamespace(slot_actions={})
    app = SimpleNamespace(config=cfg, engine=SimpleNamespace(router=router))
    TinkAgentApp.set_slot_action(app, "5", "down")
    assert cfg.slot_actions[5] == "down"


def test_start_listening_requests_mic_instead_of_opening_when_undetermined(monkeypatch):
    requested = []
    monkeypatch.setattr(setup_checks, "mic_status", lambda: "undetermined")
    monkeypatch.setattr(
        setup_checks, "request_mic",
        lambda callback=None, **kw: requested.append(callback))

    app = SimpleNamespace(
        capture=None,
        _awaiting_mic=False,
        _on_mic_for_capture="cb",
        _open_capture=lambda: (_ for _ in ()).throw(AssertionError("must not open")),
    )
    TinkAgentApp.start_listening(app, None)

    assert app.capture is None
    assert app._awaiting_mic is True
    assert requested == ["cb"]


def test_start_listening_does_not_reprompt_while_awaiting_mic(monkeypatch):
    requested = []
    monkeypatch.setattr(setup_checks, "mic_status", lambda: "undetermined")
    monkeypatch.setattr(
        setup_checks, "request_mic",
        lambda callback=None, **kw: requested.append(callback))

    app = SimpleNamespace(capture=None, _awaiting_mic=True)
    TinkAgentApp.start_listening(app, None)
    assert requested == []


def test_start_listening_opens_capture_when_authorized(monkeypatch):
    opened = []
    monkeypatch.setattr(setup_checks, "mic_status", lambda: "authorized")
    monkeypatch.setattr(
        setup_checks, "request_mic",
        lambda callback=None, **kw: (_ for _ in ()).throw(AssertionError("no prompt")))

    app = SimpleNamespace(
        capture=None,
        _awaiting_mic=False,
        _open_capture=lambda: opened.append(True),
    )
    TinkAgentApp.start_listening(app, None)
    assert opened == [True]
    assert app._awaiting_mic is False


def test_on_mic_for_capture_starts_only_when_granted(monkeypatch):
    dispatched = []
    monkeypatch.setattr(
        "tink_agent.menubar._main_thread_dispatch",
        lambda fn: dispatched.append(fn))

    app = SimpleNamespace(_awaiting_mic=True, started=[])
    app.start_listening = lambda _: app.started.append(True)

    TinkAgentApp._on_mic_for_capture(app, False)
    assert app._awaiting_mic is False
    assert dispatched == []

    app._awaiting_mic = True
    TinkAgentApp._on_mic_for_capture(app, True)
    assert app._awaiting_mic is False
    assert len(dispatched) == 1
    dispatched[0]()
    assert app.started == [True]


def test_restore_default_slot_actions_resets_and_updates_router():
    from tink_agent.config import Config
    calls = []
    cfg = SimpleNamespace(slot_actions={1: "noop", 2: "noop"},
                          save=lambda: calls.append("save"))
    router = SimpleNamespace(slot_actions={1: "noop"})
    app = SimpleNamespace(config=cfg, engine=SimpleNamespace(router=router))

    TinkAgentApp.restore_default_slot_actions(app)

    assert cfg.slot_actions == Config().slot_actions       # back to factory map
    assert router.slot_actions == Config().slot_actions     # applied to live router
    assert calls == ["save"]
