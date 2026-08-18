from tink_agent import setup_checks


def test_mic_status_maps_raw_values():
    assert setup_checks.mic_status(query_fn=lambda: 3) == "authorized"
    assert setup_checks.mic_status(query_fn=lambda: 2) == "denied"
    assert setup_checks.mic_status(query_fn=lambda: 1) == "restricted"
    assert setup_checks.mic_status(query_fn=lambda: 0) == "undetermined"
    assert setup_checks.mic_status(query_fn=lambda: 99) == "undetermined"


def test_accessibility_trusted_reflects_query():
    assert setup_checks.accessibility_trusted(query_fn=lambda: True) is True
    assert setup_checks.accessibility_trusted(query_fn=lambda: False) is False


def test_request_mic_invokes_request_fn():
    calls = []
    setup_checks.request_mic(callback="cb",
                             request_fn=lambda mt, cb: calls.append((mt, cb)))
    assert calls == [("soun", "cb")]


def test_should_defer_audio_start_only_when_undetermined():
    assert setup_checks.should_defer_audio_start("undetermined") is True
    assert setup_checks.should_defer_audio_start("authorized") is False
    assert setup_checks.should_defer_audio_start("denied") is False
    assert setup_checks.should_defer_audio_start("restricted") is False


def test_request_mic_os_path_runs_via_spawn(monkeypatch):
    seen = []

    def fake_os(media_type, callback):
        seen.append(media_type)
        callback(True)

    spawned = []
    monkeypatch.setattr(setup_checks, "_os_request_mic", fake_os)
    setup_checks.request_mic(
        callback=lambda granted: None,
        spawn_fn=lambda fn: spawned.append(fn) or fn(),
    )
    assert spawned  # not called on this stack without spawn_fn
    assert seen == ["soun"]


def test_request_mic_keeps_callback_alive_until_os_finishes(monkeypatch):
    setup_checks._pending_mic_callbacks.clear()
    released = []

    def fake_os(media_type, callback):
        released.append(list(setup_checks._pending_mic_callbacks))
        callback(True)
        released.append(list(setup_checks._pending_mic_callbacks))

    monkeypatch.setattr(setup_checks, "_os_request_mic", fake_os)
    called = []
    setup_checks.request_mic(
        callback=lambda granted: called.append(granted),
        spawn_fn=lambda fn: fn(),
    )
    assert called == [True]
    assert len(released[0]) == 1   # retained while OS prompt is outstanding
    assert released[1] == []       # dropped after the completion handler


def test_request_accessibility_invokes_prompt_fn():
    calls = []
    setup_checks.request_accessibility(prompt_fn=lambda: calls.append(1))
    assert calls == [1]


from pathlib import Path

from tink_agent.config import Config
from tink_agent.audio import DeviceNotFound

REPO = Path(__file__).resolve().parent.parent


def test_tingdisk_path():
    assert setup_checks.tingdisk_path("/Volumes", "TINGDISK") == "/Volumes/TINGDISK"


def test_is_tingdisk_mounted_uses_exists_fn():
    assert setup_checks.is_tingdisk_mounted(exists_fn=lambda p: True) is True
    assert setup_checks.is_tingdisk_mounted(exists_fn=lambda p: False) is False


def test_audio_present_true_when_resolved():
    assert setup_checks.audio_present(Config(), resolve_fn=lambda name: 5) is True


def test_audio_present_false_on_devicenotfound():
    def boom(name):
        raise DeviceNotFound("nope")
    assert setup_checks.audio_present(Config(), resolve_fn=boom) is False


def test_copy_then_files_match(tmp_path):
    tingdisk = tmp_path / "TINGDISK"
    tingdisk.mkdir()
    assert setup_checks.files_match(REPO, tingdisk) is False
    setup_checks.copy_device_config(REPO, tingdisk)
    assert (tingdisk / "config.json").exists()
    assert (tingdisk / "samples" / "1.wav").exists()
    assert (tingdisk / "samples" / "4.wav").exists()
    assert setup_checks.files_match(REPO, tingdisk) is True


def test_files_match_false_on_size_diff(tmp_path):
    tingdisk = tmp_path / "TINGDISK"
    tingdisk.mkdir()
    setup_checks.copy_device_config(REPO, tingdisk)
    (tingdisk / "config.json").write_text("x")  # wrong size
    assert setup_checks.files_match(REPO, tingdisk) is False
