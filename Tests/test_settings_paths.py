from types import SimpleNamespace

import pytest

import settings as settings_module
from app import Trainer
from dataset import Dataset
from settings import Settings


def test_installed_linux_separates_settings_and_dataset_history(
    monkeypatch, tmp_path, qt, make_dataset
):
    monkeypatch.setattr(settings_module, "sys", SimpleNamespace(platform="linux"))
    config = tmp_path / "config"
    state = tmp_path / "state"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    settings = Settings(installed=True)
    first = Dataset(make_dataset())
    second = Dataset(make_dataset())
    settings.select_dataset(first.path)

    window = Trainer(first, settings)
    window.show()
    assert window.switch_dataset(second.path)
    window.close()

    assert settings.path == config / "proofquest" / "proofquest.ini"
    assert Settings(installed=True).dataset_path() == second.path
    log_root = state / "proofquest" / "Logs"
    for dataset in (first, second):
        assert (log_root / dataset.history_key / "practice.sqlite3").is_file()
    assert not (config / "proofquest" / "Logs").exists()


@pytest.mark.parametrize("xdg_value", [None, "", "relative"])
def test_installed_linux_uses_default_xdg_roots(monkeypatch, tmp_path, xdg_value):
    monkeypatch.setattr(settings_module, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    for key in ("XDG_CONFIG_HOME", "XDG_STATE_HOME"):
        if xdg_value is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, xdg_value)

    settings = Settings(installed=True)

    assert settings.path == tmp_path / ".config" / "proofquest" / "proofquest.ini"
    assert (
        settings.history_root == tmp_path / ".local" / "state" / "proofquest" / "Logs"
    )


def test_explicit_home_overrides_installed_roots(monkeypatch, tmp_path):
    monkeypatch.setattr(settings_module, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    home = tmp_path / "custom"

    settings = Settings(home, installed=True)

    assert settings.path == home / "proofquest.ini"
    assert settings.history_root == home / "Logs"


def test_linux_source_and_portable_layouts_keep_adjacent_state(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    runtime = SimpleNamespace(platform="linux", frozen=False)
    monkeypatch.setattr(settings_module, "sys", runtime)
    source_root = settings_module.resources_directory()
    source = Settings()
    assert source.path == source_root / "proofquest.ini"
    assert source.history_root == source_root / "Logs"

    portable_root = tmp_path / "portable"
    runtime.frozen = True
    runtime.executable = str(portable_root / "ProofQuest")
    runtime._MEIPASS = str(portable_root / "_internal")
    portable = Settings()
    assert portable.path == portable_root / "proofquest.ini"
    assert portable.history_root == portable_root / "Logs"
    assert settings_module.resources_directory() == portable_root / "_internal"
