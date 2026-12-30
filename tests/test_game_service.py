from pathlib import Path

import pandas as pd
import pytest

from game_service import GameService


class _Assignment:
    def __init__(self, primary, double):
        self.primary = primary
        self.double = double

    def assign(self):
        return self.primary, self.double


def _service(temp_data_root, output_widget):
    return GameService(str(temp_data_root))


def test_game_log_path_returns_box_log_path(temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    expected = temp_data_root / "leagues" / "SFL00004" / "lastboxlog.html"
    assert Path(service.game_log_path()) == expected


def test_game_log_html_is_parsed_once(monkeypatch, temp_data_root, output_widget):
    html_path = temp_data_root / "leagues" / "SFL00004" / "lastboxlog.html"
    html_path.write_text("<html></html>", encoding="utf-8")
    calls = {"count": 0}

    def fake_read_html(*_args, **_kwargs):
        calls["count"] += 1
        return [pd.DataFrame([["A"]])]

    monkeypatch.setattr("game_service.pd.read_html", fake_read_html)
    service = _service(temp_data_root, output_widget)
    service.get_game_result()
    service._load_all_tables()

    assert calls["count"] == 1


def test_load_all_tables_uses_cache(monkeypatch, temp_data_root, output_widget):
    html_path = temp_data_root / "leagues" / "SFL00004" / "lastboxlog.html"
    html_path.write_text("<html><body><table><tr><td>A</td></tr></table></body></html>", encoding="utf-8")

    calls = {"count": 0}

    def fake_read_html(*_args, **_kwargs):
        calls["count"] += 1
        return [pd.DataFrame([["A"]])]

    monkeypatch.setattr("game_service.pd.read_html", fake_read_html)

    service = _service(temp_data_root, output_widget)
    first = service._load_all_tables()
    second = service._load_all_tables()

    assert first is second
    assert calls["count"] == 1


def test_clean_game_result_filters_and_caches(monkeypatch, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)
    raw = pd.DataFrame(
        {
            0: [
                "A B C D Start of drive",  # filtered
                    "A B C PENALTY: test",   # filtered
                "A B C D John Smith pass completed OFFENSE",  # kept
            ]
        }
    )
    monkeypatch.setattr(service, "get_game_result", lambda *_args, **_kwargs: [raw.copy()])

    cleaned = service.get_clean_game_result(output_widget)
    cleaned_again = service.get_clean_game_result(output_widget)

    assert len(cleaned) == 1
    assert cleaned_again is cleaned


def test_get_game_result_delegates_to_read_html(monkeypatch, temp_data_root, output_widget):
    html_path = temp_data_root / "leagues" / "SFL00004" / "lastboxlog.html"
    html_path.write_text("<html></html>", encoding="utf-8")

    called = {"ok": False}

    def fake_read_html(_f, **_kwargs):
        called["ok"] = True
        return [pd.DataFrame([[1]])]

    monkeypatch.setattr("game_service.pd.read_html", fake_read_html)
    service = _service(temp_data_root, output_widget)
    result = service.get_game_result()

    assert called["ok"] is True
    assert isinstance(result, list)


def test_offense_and_defense_play_personnel_handles_index_errors(temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)
    table = pd.DataFrame([["A", "B", "C", "D", "E", "F"]])
    service._all_tables = [table, table]

    off = service.get_offensive_play_personnel(0)
    deff = service.get_defensive_play_personnel(0)
    assert list(off.columns) == [0, 1, 2]
    assert list(deff.columns) == [3, 4, 5]

    assert service.get_offensive_play_personnel(99) is None
    assert service.get_defensive_play_personnel(99) is None


def test_player_name_from_play_variants(temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    assert service.get_player_name_from_play("A B C John Smith pass completed") == "John Smith"
    assert service.get_player_name_from_play("A B C D John Smith") == "D John"
    assert service.get_player_name_from_play("too short") == ""


def test_get_play_result_with_cleanup_and_missing_index(temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)
    service.cleaned_game_log = pd.DataFrame({0: ["X Play-Action. A B C OFFENSE"]})

    assert service.get_play_result(0, output_widget) == "X A B C "
    assert service.get_play_result(99, output_widget) is None


def test_get_player_performance_offense_branch(monkeypatch, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    monkeypatch.setattr(service, "get_play_result", lambda *_args, **_kwargs: "A B C D QB pass completed to John Smith 15")
    monkeypatch.setattr(service.ts, "check_if_in_roster", lambda *_args, **_kwargs: True)

    offense_df = pd.DataFrame(
        [
            ["FORMATION", "131", ""],
            ["X(SE) John Smith", "Primary, 2 Slant (5-8)", ""],
        ]
    )
    monkeypatch.setattr(service, "get_offensive_play_personnel", lambda *_args, **_kwargs: offense_df.copy())
    monkeypatch.setattr(service, "get_receivers_from_play", lambda *_args, **_kwargs: [["ok"]])

    result = service.get_player_performance_from_play(0, "Cleveland", output_widget)
    assert result is not None
    assert result.shape[0] == 1


def test_get_player_performance_defense_branch(monkeypatch, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    play = "A B C D QB pass fell incomplete to John Smith,"
    monkeypatch.setattr(service, "get_play_result", lambda *_args, **_kwargs: play)
    monkeypatch.setattr(service.ts, "check_if_in_roster", lambda *_args, **_kwargs: False)

    defense_df = pd.DataFrame(
        [
            ["FORMATION", "Man to Man", ""],
            ["LCB John Doe", "Rush Passer", "90"],
        ]
    )
    monkeypatch.setattr(service, "get_defensive_play_personnel", lambda *_args, **_kwargs: defense_df.copy())
    monkeypatch.setattr(service, "get_offensive_play_personnel", lambda *_args, **_kwargs: pd.DataFrame([["FORMATION", "131", ""]]))

    calls = {"rush": 0, "pass_def": 0}

    monkeypatch.setattr(service, "write_pass_rush_success_rate", lambda *_args, **_kwargs: calls.__setitem__("rush", calls["rush"] + 1))
    monkeypatch.setattr(service, "get_pass_defenders_from_play", lambda *_args, **_kwargs: calls.__setitem__("pass_def", calls["pass_def"] + 1) or [])

    result = service.get_player_performance_from_play(0, "Cleveland", output_widget)
    assert result is not None
    assert calls["rush"] == 1
    assert calls["pass_def"] == 1


def test_get_player_performance_defense_branch_skips_accepted_penalty(monkeypatch, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    play = "A B C D QB pass fell incomplete to John Smith, PENALTY on defense"
    monkeypatch.setattr(service, "get_play_result", lambda *_args, **_kwargs: play)
    monkeypatch.setattr(service.ts, "check_if_in_roster", lambda *_args, **_kwargs: False)

    defense_df = pd.DataFrame(
        [
            ["FORMATION", "Man to Man", ""],
            ["LCB John Doe", "Rush Passer", "90"],
        ]
    )
    monkeypatch.setattr(service, "get_defensive_play_personnel", lambda *_args, **_kwargs: defense_df.copy())
    monkeypatch.setattr(service, "get_offensive_play_personnel", lambda *_args, **_kwargs: pd.DataFrame([["FORMATION", "131", ""]]))

    calls = {"rush": 0, "pass_def": 0}
    monkeypatch.setattr(service, "write_pass_rush_success_rate", lambda *_args, **_kwargs: calls.__setitem__("rush", calls["rush"] + 1))
    monkeypatch.setattr(service, "get_pass_defenders_from_play", lambda *_args, **_kwargs: calls.__setitem__("pass_def", calls["pass_def"] + 1) or [])

    service.get_player_performance_from_play(0, "Cleveland", output_widget)
    assert calls["rush"] == 0
    assert calls["pass_def"] == 0


# The wording of a holding call that wipes out a touchdown, as it appears in the game log.
HOLDING_TD_PLAY = (
    "1-3-CLE03 (2Q: 15:00) Ezra Schechter pass completed to RB Rico Singer for 3 yards and a "
    "TOUCHDOWN! PENALTY: G Wesley Carey of Detroit was called for Offensive Holding. "
)


def test_get_player_performance_defense_branch_skips_holding_called_back(monkeypatch, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    monkeypatch.setattr(service, "get_play_result", lambda *_args, **_kwargs: HOLDING_TD_PLAY)
    monkeypatch.setattr(service.ts, "check_if_in_roster", lambda *_args, **_kwargs: False)
    defense_df = pd.DataFrame([["FORMATION", "43 Under, Regular Personnel, Cover-1, Buzz", ""],
                               ["MLB C.Kaiafas", "Short Zone", "+++"]])
    monkeypatch.setattr(service, "get_defensive_play_personnel", lambda *_args, **_kwargs: defense_df.copy())
    monkeypatch.setattr(service, "get_offensive_play_personnel", lambda *_args, **_kwargs: pd.DataFrame([["FORMATION", "122", ""]]))

    calls = {"rush": 0, "pass_def": 0}
    monkeypatch.setattr(service, "write_pass_rush_success_rate", lambda *_args, **_kwargs: calls.__setitem__("rush", calls["rush"] + 1))
    monkeypatch.setattr(service, "get_pass_defenders_from_play", lambda *_args, **_kwargs: calls.__setitem__("pass_def", calls["pass_def"] + 1) or [])

    service.get_player_performance_from_play(0, "Cleveland", output_widget)
    assert calls == {"rush": 0, "pass_def": 0}


def test_get_player_performance_offense_branch_skips_holding_called_back(monkeypatch, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    monkeypatch.setattr(service, "get_play_result", lambda *_args, **_kwargs: HOLDING_TD_PLAY)
    monkeypatch.setattr(service.ts, "check_if_in_roster", lambda *_args, **_kwargs: True)
    offense_df = pd.DataFrame([["FORMATION", "122", ""], ["RB R.Singer", "Primary, 1 Out (5-8)", ""]])
    monkeypatch.setattr(service, "get_offensive_play_personnel", lambda *_args, **_kwargs: offense_df.copy())

    calls = {"receivers": 0}
    monkeypatch.setattr(service, "get_receivers_from_play", lambda *_args, **_kwargs: calls.__setitem__("receivers", calls["receivers"] + 1) or [])

    service.get_player_performance_from_play(0, "Cleveland", output_widget)
    assert calls["receivers"] == 0


def test_get_player_performance_defense_branch_includes_declined_penalty(monkeypatch, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    play = "A B C D QB pass fell incomplete to John Smith, PENALTY declined"
    monkeypatch.setattr(service, "get_play_result", lambda *_args, **_kwargs: play)
    monkeypatch.setattr(service.ts, "check_if_in_roster", lambda *_args, **_kwargs: False)

    defense_df = pd.DataFrame(
        [
            ["FORMATION", "Man to Man", ""],
            ["LCB John Doe", "Rush Passer", "90"],
        ]
    )
    monkeypatch.setattr(service, "get_defensive_play_personnel", lambda *_args, **_kwargs: defense_df.copy())
    monkeypatch.setattr(service, "get_offensive_play_personnel", lambda *_args, **_kwargs: pd.DataFrame([["FORMATION", "131", ""]]))

    calls = {"rush": 0, "pass_def": 0}
    monkeypatch.setattr(service, "write_pass_rush_success_rate", lambda *_args, **_kwargs: calls.__setitem__("rush", calls["rush"] + 1))
    monkeypatch.setattr(service, "get_pass_defenders_from_play", lambda *_args, **_kwargs: calls.__setitem__("pass_def", calls["pass_def"] + 1) or [])

    service.get_player_performance_from_play(0, "Cleveland", output_widget)
    assert calls["rush"] == 1
    assert calls["pass_def"] == 1


def test_get_player_performance_missing_play(monkeypatch, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)
    monkeypatch.setattr(service, "get_play_result", lambda *_args, **_kwargs: None)

    assert service.get_player_performance_from_play(0, "Cleveland", output_widget) is None


def test_get_receivers_from_play_and_pivot(in_temp_cwd, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    offense = pd.DataFrame(
        [
            ["FORMATION", "131", ""],
            ["X(SE) John Smith", "Primary, 2 Slant (5-8)", ""],
            ["Z(FL) Mark Jones", "Secondary, 1 Out (5-8)", ""],
        ]
    )
    play = "A B C D QB pass completed to Alpha Beta Smith for 15 yards"

    rows = service.get_receivers_from_play(play, offense, "131", output_widget)

    assert rows
    assert Path("receivers_in_game.csv").exists()


def test_write_receiver_pivot_summary_missing_and_empty(in_temp_cwd, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    service.write_receiver_pivot_summary("does_not_exist.csv", output_widget)
    assert any("Cannot create pivot summary" in msg for msg in output_widget.messages)

    pd.DataFrame(columns=["Player Name", "Yards", "Caught?", "Route"]).to_csv("empty.csv", index=False)
    service.write_receiver_pivot_summary("empty.csv", output_widget)
    assert any("is empty" in msg and "pivot summary" in msg for msg in output_widget.messages)


def test_get_coverage_assignment_dispatch(temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    assert service.get_coverage_assignment("r", "p", "o", "Man to Man") is not None
    assert service.get_coverage_assignment("r", "p", "o", "Tampa-2") is not None
    assert service.get_coverage_assignment("r", "p", "o", "Cover-1") is not None
    assert service.get_coverage_assignment("r", "p", "o", "Cover-2") is not None
    assert service.get_coverage_assignment("r", "p", "o", "Cover-3 Sky") is not None
    assert service.get_coverage_assignment("r", "p", "o", "Cover-3 Cloud") is not None
    assert service.get_coverage_assignment("r", "p", "o", "Cover-4") is not None
    assert service.get_coverage_assignment("r", "p", "o", "Press-1") is not None
    assert service.get_coverage_assignment("r", "p", "o", "Press-2") is not None
    assert service.get_coverage_assignment("r", "p", "o", "Unknown") is None


def test_normalize_defensive_personnel(temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)
    df = pd.DataFrame([["LCB John Doe", "Man", "88"]])

    norm = service.normalize_defensive_play_personnel(df)
    assert list(norm.columns) == ["Position", "Player", "Assignment", "Rating"]
    assert norm.iloc[0]["Position"] == "LCB"


def test_write_pass_rush_success_rate(in_temp_cwd, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    defenders = pd.DataFrame(
        [
            {"Position": "LCB", "Player": "John Doe", "Assignment": "Rush Passer", "Rating": 80},
            {"Position": "SS", "Player": "Jim Beam", "Assignment": "Blitz Passer", "Rating": 79},
            {"Position": "FS", "Player": "Safe Guy", "Assignment": "Zone", "Rating": 77},
        ]
    )
    service.write_pass_rush_success_rate(defenders, "Man to Man", "131", "QB sacked", output_widget, play_index=0)
    assert Path("pass_rush_success_rate.csv").exists()
    # The summary is built once, after all plays, not on every play.
    assert not Path("defensive_pass_rush_pivot_summary.csv").exists()
    written = pd.read_csv("pass_rush_success_rate.csv")
    assert "Offensive Formation" in written.columns
    assert str(written.iloc[0]["Offensive Formation"]) == "131"

    service.finalize_defensive_outputs(output_widget)
    assert Path("defensive_pass_rush_pivot_summary.csv").exists()


def test_write_defensive_pivot_summary_missing_and_empty(in_temp_cwd, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    service.write_defensive_pivot_summary("does_not_exist.csv", output_widget)
    assert any("Cannot create defensive pivot summary" in msg for msg in output_widget.messages)

    pd.DataFrame(
        columns=[
            "Play Index",
            "Defender Name",
            "Defender Position",
            "Defense Coverage",
            "Formation/Coverage",
            "Offensive Formation",
            "Blitz",
            "Blitz Occurred",
            "Pass Rush Success",
        ]
    ).to_csv("empty_pass_rush.csv", index=False)
    service.write_defensive_pivot_summary("empty_pass_rush.csv", output_widget)
    assert any("empty_pass_rush.csv is empty" in msg for msg in output_widget.messages)


def test_write_defensive_pivot_summary_creates_three_tables(in_temp_cwd, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    pd.DataFrame(
        [
            {
                "Play Index": 10,
                "Defender Name": "John Doe",
                "Defender Position": "LCB",
                "Defense Coverage": "Rush Passer",
                "Formation/Coverage": "Man to Man",
                "Offensive Formation": "131",
                "Blitz": 0,
                "Blitz Occurred": 1,
                "Pass Rush Success": 1,
            },
            {
                "Play Index": 10,
                "Defender Name": "Jim Beam",
                "Defender Position": "SS",
                "Defense Coverage": "Blitz Passer",
                "Formation/Coverage": "Man to Man",
                "Offensive Formation": "131",
                "Blitz": 1,
                "Blitz Occurred": 1,
                "Pass Rush Success": 0,
            },
            {
                "Play Index": 10,
                "Defender Name": "John Doe",
                "Defender Position": "LCB",
                "Defense Coverage": "Rush Passer",
                "Formation/Coverage": "Man to Man",
                "Offensive Formation": "131",
                "Blitz": 0,
                "Blitz Occurred": 1,
                "Pass Rush Success": 0,
            },
            {
                "Play Index": 11,
                "Defender Name": "Carl Edge",
                "Defender Position": "DE",
                "Defense Coverage": "Rush Passer",
                "Formation/Coverage": "Cover-2",
                "Offensive Formation": "112",
                "Blitz": 0,
                "Blitz Occurred": 0,
                "Pass Rush Success": 1,
            },
        ]
    ).to_csv("pass_rush_success_rate.csv", index=False)

    service.write_defensive_pivot_summary("pass_rush_success_rate.csv", output_widget)

    assert Path("defensive_pass_rush_pivot_summary.csv").exists()
    summary_text = Path("defensive_pass_rush_pivot_summary.csv").read_text(encoding="utf-8")
    assert "Pivot Table - Pass Rush Success Rate Per Coverage" in summary_text
    assert "Pivot Table - Pass Rush Success Rate Per Play With Blitz" in summary_text
    assert "Pivot Table - Player Pass Rush Success Rate Per Rush" in summary_text
    assert "Man to Man,1,1,1.0" in summary_text
    assert "Man to Man,1,2,0.5" not in summary_text
    assert "Yes,1,1,1.0" in summary_text
    assert "Yes,1,2,0.5" not in summary_text
    assert "John Doe,1,1,1.0" in summary_text
    assert "John Doe,1,2,0.5" not in summary_text


def test_write_pass_rush_success_rate_no_rows(in_temp_cwd, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)
    defenders = pd.DataFrame(
        [{"Position": "FS", "Player": "Safe Guy", "Assignment": "Zone", "Rating": 77}]
    )
    service.write_pass_rush_success_rate(defenders, "Cover-2", "Shotgun", "QB pass completed", output_widget, play_index=0)
    assert not Path("pass_rush_success_rate.csv").exists()


def test_get_pass_defenders_from_play(in_temp_cwd, monkeypatch, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)

    monkeypatch.setattr(service, "get_coverage_assignment", lambda *_args, **_kwargs: _Assignment("LCB", "SS"))

    offense = pd.DataFrame(
        [
            ["FORMATION", "131", ""],
            ["X(SE) John Smith", "Primary, 2 Slant (5-8)", ""],
        ]
    )
    defense = pd.DataFrame(
        [
            ["LCB John Doe", "Man-to-Man", "90"],
            ["SS Jim Beam", "Double X(SE)", "85"],
        ]
    )
    play = "A B C D QB pass completed to Alpha Beta Smith for 15 yards"

    result = service.get_pass_defenders_from_play("Man to Man", play, defense, output_widget, offense)

    assert result
    assert Path("pass_def_in_game.csv").exists()
    row = pd.read_csv("pass_def_in_game.csv").iloc[0]
    assert row["Player Name"] == "John Doe"
    assert row["Coverage"] == "Man-to-Man"


@pytest.mark.parametrize("non_coverage", ["Spy on QB", "Blitz Passer", "Rush Passer"])
def test_get_pass_defenders_skips_defender_not_in_coverage(
    in_temp_cwd, monkeypatch, temp_data_root, output_widget, non_coverage
):
    service = _service(temp_data_root, output_widget)

    # The Press-2 call puts the MLB on Y, but in the play he was not covering anyone.
    monkeypatch.setattr(service, "get_coverage_assignment", lambda *_args, **_kwargs: _Assignment("MLB", "SS"))

    offense = pd.DataFrame(
        [
            ["FORMATION", "131", ""],
            ["TE John Smith", "Primary, W Wheel (9-18)", ""],
        ]
    )
    defense = pd.DataFrame(
        [
            ["MLB Chris Kaiafas", non_coverage, "90"],
            ["SS Mike Bell", "Deep Zone", "85"],
        ]
    )
    play = "A B C D QB pass completed to Alpha Beta Smith for 10 yards"

    service.get_pass_defenders_from_play("43 Under, Regular Personnel, Press-2", play, defense, output_widget, offense)

    row = pd.read_csv("pass_def_in_game.csv", keep_default_na=False).iloc[0]
    # The deep defender takes the credit; the non-covering MLB does not appear.
    assert row["Player Name"] == "Mike Bell"
    assert row["Position"] == "SS"
    assert row["Coverage"] == "Deep Zone"
    assert row["DC Player Name"] == ""
    assert "Chris Kaiafas" not in Path("pass_def_in_game.csv").read_text()


def test_get_pass_defenders_spy_with_no_double_marks_receiver_uncovered(
    in_temp_cwd, monkeypatch, temp_data_root, output_widget
):
    service = _service(temp_data_root, output_widget)
    monkeypatch.setattr(service, "get_coverage_assignment", lambda *_args, **_kwargs: _Assignment("MLB", None))

    offense = pd.DataFrame([["FORMATION", "131", ""], ["TE John Smith", "Primary, W Wheel (9-18)", ""]])
    defense = pd.DataFrame([["MLB Chris Kaiafas", "Spy on QB", "90"]])
    play = "A B C D QB pass completed to Alpha Beta Smith for 10 yards"

    credited = service.get_pass_defenders_from_play(
        "43 Under, Regular Personnel, Press-2", play, defense, output_widget, offense)

    # Nobody is credited, and the Coverage column says why the receiver was open.
    assert credited == []
    row = pd.read_csv("pass_def_in_game.csv", keep_default_na=False).iloc[0]
    assert row["Player Name"] == ""
    assert row["Position"] == ""
    assert row["Coverage"] == "Uncovered (MLB spied the QB)"
    assert "Chris Kaiafas" not in Path("pass_def_in_game.csv").read_text()


@pytest.mark.parametrize(
    "assignment, coverage",
    [
        ("Blitz Passer", "Uncovered (LCB blitzed)"),
        ("Rush Passer", "Uncovered (LCB rushed)"),
    ],
)
def test_blitzing_or_rushing_defender_leaves_receiver_uncovered(
    in_temp_cwd, monkeypatch, temp_data_root, output_widget, assignment, coverage
):
    service = _service(temp_data_root, output_widget)
    monkeypatch.setattr(service, "get_coverage_assignment", lambda *_args, **_kwargs: _Assignment("LCB", None))

    offense = pd.DataFrame([["FORMATION", "113", ""], ["Z(FL) Joe Banks", "Primary, 8 Post (19-26)", ""]])
    defense = pd.DataFrame([["LCB Kyle Ward", assignment, "70"]])
    play = "1-10-BUF25 (2Q: 09:00) Ray Dunn pass completed to WR Joe Banks for 30 yards."

    service.get_pass_defenders_from_play("True 34, Nickel Personnel, Press-2", play, defense, output_widget, offense)

    row = pd.read_csv("pass_def_in_game.csv", keep_default_na=False).iloc[0]
    assert (row["Player Name"], row["Coverage"], row["Yards"]) == ("", coverage, 30)
    assert f"Z(FL) Joe Banks was left uncovered: {coverage}." in output_widget.messages


def test_short_zone_primary_on_deep_route_hands_off_to_deep_zone_double():
    from game_service import promote_deep_zone_on_deep_route

    primary, double = promote_deep_zone_on_deep_route(
        '7 Corner (19-26)',
        ('NB', 'K.Berosik', 'Short Zone'),
        ('SS', 'H.Hammond', 'Deep Zone'),
    )
    assert primary == ('SS', 'H.Hammond', 'Deep Zone')
    assert double == ('', '', '')


def test_short_zone_primary_on_wheel_hands_off_to_deep_zone_double():
    from game_service import promote_deep_zone_on_deep_route

    primary, double = promote_deep_zone_on_deep_route(
        'W Wheel (9-18)',
        ('NB', 'K.Berosik', 'Short Zone'),
        ('SS', 'H.Hammond', 'Deep Zone'),
    )
    assert primary == ('SS', 'H.Hammond', 'Deep Zone')
    assert double == ('', '', '')


@pytest.mark.parametrize(
    "route, primary, double",
    [
        # Short route: the short zone defender keeps the receiver.
        ('2 Slant (5-8)', ('NB', 'A', 'Short Zone'), ('SS', 'B', 'Deep Zone')),
        # Man coverage underneath with a deep safety over the top is a real double.
        ('W Wheel (9-18)', ('LCB', 'A', 'Man-to-Man'), ('SS', 'B', 'Deep Zone')),
        ('8 Post (19-26)', ('NB', 'A', 'Bump and Run'), ('FS', 'B', 'Deep Zone')),
        # Explicit doubles from the play table stay as they are.
        ('7 Corner (19-26)', ('NB', 'A', 'Short Zone'), ('RCB', 'B', 'Double Coverage Receiver')),
        # No double to hand off to.
        ('9 Fade (27-39)', ('LCB', 'A', 'Short Zone'), ('', '', '')),
    ],
)
def test_deep_zone_promotion_leaves_other_pairs_alone(route, primary, double):
    from game_service import promote_deep_zone_on_deep_route

    assert promote_deep_zone_on_deep_route(route, primary, double) == (primary, double)


def _cover3_sky_play_table():
    # From a real play: FOF dropped the LCB into a short zone and sent the NB deep.
    return pd.DataFrame(
        [
            ('SLB', 'S.Lucier', 'Short Zone'),
            ('SILB', 'B.Bensen', 'Short Zone'),
            ('WLB', 'C.Mohr', 'Blitz Passer'),
            ('LCB', 'H.Reynolds', 'Short Zone'),
            ('RCB', 'K.Berosik', 'Deep Zone'),
            ('NB', 'G.Givens', 'Deep Zone'),
            ('SS', 'J.Covington', 'Short Zone'),
            ('FS', 'B.Boyer', 'Deep Zone'),
        ],
        columns=['Position', 'Player', 'Assignment'],
    )


def test_short_zone_primary_without_double_goes_to_deep_defender_on_his_side():
    from coverage_assignments import Cover3SkyAssignment
    from game_service import find_deep_zone_defender

    coverage = Cover3SkyAssignment(
        '5 Deep Out (13-18)', 'Y', '113t Personnel, Weak formation, Shotgun',
        'True 34, Nickel Personnel, Cover-3 Sky')
    assert coverage.assign() == ('LCB', None)

    assert find_deep_zone_defender(
        _cover3_sky_play_table(), coverage.deep_zone_candidates()
    ) == ('NB', 'G.Givens', 'Deep Zone')


def test_deep_zone_candidates_start_with_the_coverage_deep_defender():
    from coverage_assignments import Cover3SkyAssignment, Cover4Assignment

    weak_post = Cover3SkyAssignment(
        '8 Post (19-26)', 'X(SE)', '113 Personnel, Strong formation',
        '43 Under, Nickel Personnel, Cover-3 Sky')
    assert weak_post.deep_zone_candidates()[0] == 'FS'

    strong_fade = Cover4Assignment(
        '9 Fade (27-39)', 'Z(FL)', '113 Personnel, Strong formation',
        '43 Under, Nickel Personnel, Cover-4')
    assert strong_fade.deep_zone_candidates()[:2] == ['LCB', 'SS']


def test_find_deep_zone_defender_returns_none_when_nobody_played_deep():
    from game_service import find_deep_zone_defender

    table = _cover3_sky_play_table()
    table['Assignment'] = 'Short Zone'
    assert find_deep_zone_defender(table, ['LCB', 'SS', 'FS']) is None


def test_deep_zone_primary_on_short_route_goes_to_short_defender_on_his_side():
    from coverage_assignments import Cover3SkyAssignment
    from game_service import find_short_zone_defender

    # From a real play: the slot ran an out while the NB played a deep third.
    table = pd.DataFrame(
        [
            ('SLB', 'S.Lucier', 'Short Zone'),
            ('SILB', 'B.Bensen', 'Blitz Passer'),
            ('WLB', 'C.Mohr', 'Short Zone'),
            ('LCB', 'H.Reynolds', 'Short Zone'),
            ('RCB', 'K.Berosik', 'Deep Zone'),
            ('NB', 'G.Givens', 'Deep Zone'),
            ('SS', 'J.Covington', 'Short Zone'),
            ('FS', 'B.Boyer', 'Deep Zone'),
        ],
        columns=['Position', 'Player', 'Assignment'],
    )
    coverage = Cover3SkyAssignment(
        '1 Out (5-8)', 'R', '113 Personnel, Strong formation, Pistol',
        'True 34, Nickel Personnel, Cover-3 Sky')
    assert coverage.assign()[0] == 'NB'

    assert find_short_zone_defender(
        table, coverage.short_zone_candidates()
    ) == ('WLB', 'C.Mohr', 'Short Zone')


def test_deep_zone_primary_on_short_route_hands_off_to_short_zone_double():
    from game_service import promote_short_zone_on_short_route

    primary, double = promote_short_zone_on_short_route(
        '2 Slant (5-8)', ('FS', 'A', 'Deep Zone'), ('MLB', 'B', 'Short Zone'))
    assert primary == ('MLB', 'B', 'Short Zone')
    assert double == ('', '', '')


def test_tampa2_mlb_keeps_short_routes_in_deep_zone():
    from coverage_assignments import Tampa2CoverageAssignment
    from game_service import promote_short_zone_on_short_route

    assert 'MLB' in Tampa2CoverageAssignment.DEEP_ZONE_UNDERNEATH
    pair = (('MLB', 'A', 'Deep Zone'), ('SLB', 'B', 'Short Zone'))
    assert promote_short_zone_on_short_route(
        '2 Slant (5-8)', *pair, Tampa2CoverageAssignment.DEEP_ZONE_UNDERNEATH) == pair


@pytest.mark.parametrize(
    "route, primary, double",
    [
        # Deep route: the deep zone defender keeps the receiver.
        ('8 Post (19-26)', ('FS', 'A', 'Deep Zone'), ('MLB', 'B', 'Short Zone')),
        # Man coverage on a short route is left alone.
        ('2 Slant (5-8)', ('NB', 'A', 'Man-to-Man'), ('', '', '')),
    ],
)
def test_short_zone_promotion_leaves_other_pairs_alone(route, primary, double):
    from game_service import promote_short_zone_on_short_route

    assert promote_short_zone_on_short_route(route, primary, double) == (primary, double)


def _defense_table():
    return pd.DataFrame([["LCB", "K.Ward", "Man-to-Man", "70"]],
                        columns=["Position", "Player", "Assignment", "Rating"])


def test_no_defender_message_for_an_unknown_coverage_call(temp_data_root, output_widget):
    from game_service import Receiver

    service = _service(temp_data_root, output_widget)
    receiver = Receiver("X(SE)", "J.Banks", "Primary", "2 Slant (5-8)", "X(SE)")
    primary, _double = service._credit_coverage(None, receiver, _defense_table(),
                                                "Goal Line, Mystery", output_widget)

    assert primary == (None, "", "")
    assert output_widget.messages[-1] == (
        "No coverage rules for the call 'Goal Line, Mystery', so no defender is credited "
        "for X(SE) J.Banks (2 Slant (5-8)).")


def test_no_defender_message_when_the_rules_assign_nobody(temp_data_root, output_widget):
    from game_service import Receiver

    service = _service(temp_data_root, output_widget)
    receiver = Receiver("TE", "R.Doan", "Outlet", "5 Flat (0-3)", "Y")
    primary, _double = service._credit_coverage(_Assignment(None, None), receiver, _defense_table(),
                                                "43 Under, Regular Personnel, Cover-2", output_widget)

    assert primary == (None, "", "")
    assert output_widget.messages[-1] == (
        "The coverage rules assign no defender to Y R.Doan (5 Flat (0-3)) "
        "against '43 Under, Regular Personnel, Cover-2'.")
    assert not any("assigned position None" in m for m in output_widget.messages)


@pytest.mark.parametrize(
    "play, rushers",
    [
        (("1-10-CLE28 (3Q: 14:31) Rodney Hoitink sacked by OLB Sherman Lucier and DE Otis Ashcraft "
          "for a loss of 7 yards. Lucier ran right past Sedrick Boyd."), ["Sherman Lucier", "Otis Ashcraft"]),
        ("2-3-BUF03 (3Q: 11:23) Rodney Hoitink sacked by DT Grady Gottesmann for a loss of 7 yards.",
         ["Grady Gottesmann"]),
        (("3-10-CLE16 (2Q: 05:02) Josh Allen pass fell incomplete, intended for WR Amir Owens. "
          "DT A.J. Rubble hurried the quarterback into a bad throw."), ["A.J. Rubble"]),
        ("1-10-BUF25 (2Q: 09:00) Ray Dunn pass completed to WR Joe Banks for 8 yards.", []),
    ],
)
def test_get_pass_rushers_from_play(temp_data_root, output_widget, play, rushers):
    service = _service(temp_data_root, output_widget)
    assert service.get_pass_rushers_from_play(play) == rushers


def test_shared_sack_credits_both_rushers(in_temp_cwd, temp_data_root, output_widget):
    service = _service(temp_data_root, output_widget)
    defenders = pd.DataFrame(
        [
            {"Position": "SLB", "Player": "S.Lucier", "Assignment": "Blitz Passer", "Rating": 70},
            {"Position": "RDE", "Player": "O.Ashcraft", "Assignment": "Rush Passer", "Rating": 72},
            {"Position": "LDE", "Player": "T.Adrine", "Assignment": "Rush Passer", "Rating": 75},
            {"Position": "FS", "Player": "Safe Guy", "Assignment": "Deep Zone", "Rating": 77},
        ]
    )
    service.write_pass_rush_success_rate(
        defenders, "43 Under, Regular Personnel, Cover-2", "113 Personnel, Weak formation",
        "1-10-CLE28 (3Q: 14:31) Rodney Hoitink sacked by OLB Sherman Lucier and DE Otis Ashcraft "
        "for a loss of 7 yards.", output_widget, play_index=0)

    written = pd.read_csv("pass_rush_success_rate.csv")
    success = dict(zip(written["Defender Name"], written["Pass Rush Success"]))
    assert success == {"S.Lucier": 1, "O.Ashcraft": 1, "T.Adrine": 0}
