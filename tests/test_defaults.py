"""First-run settings: applied once, and once more when Kodi did not exit normally."""
import importlib
import json
import sys
import types

import pytest


@pytest.fixture
def defaults(monkeypatch, tmp_path):
    calls = []

    def rpc(request):
        calls.append(json.loads(request)["params"])
        return json.dumps({"id": 1, "result": True})

    xbmc = types.SimpleNamespace(executeJSONRPC=rpc, log=lambda *a, **k: None, LOGDEBUG=0, LOGINFO=1, LOGWARNING=2, LOGERROR=3)
    addon = types.SimpleNamespace(getAddonInfo=lambda key: str(tmp_path / "profile"))
    monkeypatch.setitem(sys.modules, "xbmc", xbmc)
    monkeypatch.setitem(sys.modules, "xbmcaddon", types.SimpleNamespace(Addon=lambda *a: addon))
    monkeypatch.setitem(sys.modules, "xbmcvfs", types.SimpleNamespace(translatePath=lambda path: path))
    module = importlib.reload(importlib.import_module("resources.lib.defaults"))  # with these xbmc modules
    monkeypatch.setattr(module, "log", types.SimpleNamespace(info=lambda m: None, warning=lambda m: pytest.fail(m)))
    module.calls = calls
    return module


def test_applied_once_after_a_normal_exit(defaults):
    defaults.apply_once()
    assert [c["setting"] for c in defaults.calls] == [name for _, name, _ in defaults.SETTINGS]
    defaults.confirm()
    defaults.apply_once()
    assert len(defaults.calls) == len(defaults.SETTINGS)


def test_applied_a_second_time_after_a_crash_but_not_a_third(defaults):
    for _ in range(4):
        defaults.apply_once()
    assert len(defaults.calls) == 2 * len(defaults.SETTINGS)


def test_profile_that_confirmed_nothing_stays_untouched(defaults):
    defaults.confirm()
    defaults.apply_once()
    assert len(defaults.calls) == len(defaults.SETTINGS)


def old_marker(tmp_path, text):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "defaults-applied").write_text(text)


def new_ones(defaults):
    return [name for since, name, _ in defaults.SETTINGS if since == 2]


def test_update_sets_only_the_new_ones(defaults, tmp_path):
    old_marker(tmp_path, "done")
    defaults.apply_once()
    assert [c["setting"] for c in defaults.calls] == new_ones(defaults)
    defaults.confirm()
    defaults.apply_once()
    assert len(defaults.calls) == 1


def test_update_and_crash_sets_only_the_new_ones_again(defaults, tmp_path):
    old_marker(tmp_path, "done")
    for _ in range(4):
        defaults.apply_once()
    assert [c["setting"] for c in defaults.calls] == 2 * new_ones(defaults)


def test_update_after_an_unconfirmed_first_session(defaults, tmp_path):
    old_marker(tmp_path, "pending")
    defaults.apply_once()
    assert len(defaults.calls) == len(defaults.SETTINGS)


def test_an_empty_marker_counts_as_the_first_version(defaults, tmp_path):
    old_marker(tmp_path, "")
    defaults.apply_once()
    assert [c["setting"] for c in defaults.calls] == new_ones(defaults)


def test_turned_off_and_on_again_and_restored(defaults):
    defaults.apply_once()
    defaults.confirm()
    assert defaults.allowed()
    defaults.allow(False)
    del defaults.calls[:]
    defaults.apply_once()
    defaults.confirm()
    assert not defaults.allowed() and defaults.calls == []
    defaults.allow(True)
    assert defaults.allowed() and len(defaults.calls) == len(defaults.SETTINGS)
    del defaults.calls[:]
    defaults.restore()
    assert not defaults.allowed()
    assert defaults.calls == [{"setting": name} for _, name, _ in defaults.SETTINGS]
