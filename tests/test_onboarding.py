from types import SimpleNamespace

from tink_agent import setup_checks
from tink_agent.onboarding import OnboardingController


def test_grant_requests_mic_without_stacking_accessibility(monkeypatch):
    mic, ax = [], []
    monkeypatch.setattr(
        setup_checks, "request_mic",
        lambda callback=None, **kw: mic.append(callback))
    monkeypatch.setattr(
        setup_checks, "request_accessibility",
        lambda **kw: ax.append(1))

    OnboardingController._grant(SimpleNamespace(_after_mic_prompt="cb"))

    assert len(mic) == 1
    assert ax == []  # Accessibility waits until the mic prompt is decided


def test_after_mic_prompt_asks_accessibility_and_starts_when_granted(monkeypatch):
    ax, started, dispatched = [], [], []
    monkeypatch.setattr(
        setup_checks, "request_accessibility",
        lambda **kw: ax.append(1))
    # Imported inside _after_mic_prompt; patch the module it will bind.
    import PyObjCTools.AppHelper as AppHelper
    monkeypatch.setattr(AppHelper, "callAfter", lambda fn: dispatched.append(fn))

    app = SimpleNamespace(start_listening=lambda _: started.append(True))
    OnboardingController._after_mic_prompt(SimpleNamespace(app=app), True)
    assert len(dispatched) == 1
    dispatched[0]()
    assert ax == [1]
    assert started == [True]


def test_after_mic_prompt_still_asks_accessibility_when_denied(monkeypatch):
    ax, started, dispatched = [], [], []
    monkeypatch.setattr(
        setup_checks, "request_accessibility",
        lambda **kw: ax.append(1))
    import PyObjCTools.AppHelper as AppHelper
    monkeypatch.setattr(AppHelper, "callAfter", lambda fn: dispatched.append(fn))

    app = SimpleNamespace(start_listening=lambda _: started.append(True))
    OnboardingController._after_mic_prompt(SimpleNamespace(app=app), False)
    dispatched[0]()
    assert ax == [1]
    assert started == []
