import os
from pathlib import Path

import settings


def test_league_paths_use_league_id(tmp_path):
    assert Path(settings.league_data_file(str(tmp_path), "player_record.csv")) == (
        tmp_path / "leaguedata" / settings.LEAGUE_ID / "player_record.csv")
    assert Path(settings.league_file(str(tmp_path), "lastboxlog.html")) == (
        tmp_path / "leagues" / settings.LEAGUE_ID / "lastboxlog.html")


def test_output_path_defaults_to_working_directory(monkeypatch):
    monkeypatch.setattr(settings, "OUTPUT_DIR", "")
    assert settings.output_path("receivers_in_game.csv") == "receivers_in_game.csv"


def test_output_path_uses_output_dir_when_set(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "OUTPUT_DIR", str(tmp_path))
    assert settings.output_path("receivers_in_game.csv") == os.path.join(str(tmp_path), "receivers_in_game.csv")
