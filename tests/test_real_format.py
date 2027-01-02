"""End-to-end tests on a box log written in FOF8's real lastboxlog.html format.

The play sentences, the nested personnel tables and the non-play rows (coin toss,
kickoff, quarter breaks, pre-snap penalties) follow the layout of a real FOF8 box log;
the names are made up. The other tests use short stand-in strings, so these are the
ones that check the parsing against what the game actually writes.
"""
from pathlib import Path

import pandas as pd
import pytest

from front_office_football_service import FrontOfficeFootballService
from game_service import (
    GameService,
    coverage_call,
    parse_completion,
    parse_intended_receiver,
)

OUR_TEAM = "Cleveland"

QB_ROW = ("QB S.Ortiz", "")
LINEMEN = [("LT M.Ford", ""), ("LG S.Boyd", ""), ("C B.Park", ""), ("RG M.Lee", ""), ("RT M.Stark", "")]


def _defense(coverage_assignments=None):
    # Cleveland's defense in a 4-3: linemen rush, the rest are in coverage.
    rows = [
        ("LDE L.Moss", "Rush Passer"), ("1tcDT A.Rubio", "Rush Passer"),
        ("3tcDT N.Ogle", "Rush Passer"), ("RDE R.Scott", "Rush Passer"),
        ("SLB R.Flem", "Short Zone"), ("MLB C.Kai", "Short Zone"), ("WLB T.Stev", "Short Zone"),
        ("LCB H.Reed", "Short Zone"), ("RCB K.Ward", "Short Zone"),
        ("SS M.Hale", "Deep Zone"), ("FS B.Boyer", "Deep Zone"),
    ]
    return [(name, (coverage_assignments or {}).get(name.split()[0], assignment)) for name, assignment in rows]


def _opponent_defense():
    # Buffalo's defense when Cleveland has the ball.
    return [(f"{pos} X.Def{i}", "Rush Passer" if i < 4 else "Short Zone")
            for i, pos in enumerate(["LDE", "1tcDT", "3tcDT", "RDE", "SLB", "MLB", "WLB",
                                     "LCB", "RCB", "SS", "FS"])]


def _play(text, off_formation, def_formation, offense, defense):
    cells = []
    for (off_player, route), (def_player, assignment) in zip(offense, defense):
        route_cell = route or "<BR>"
        cells.append(
            f"<TR><TD><FONT>{off_player}</FONT></TD><TD><FONT>{route_cell}</FONT></TD>"
            f"<TD ALIGN=LEFT><FONT>+++</FONT></TD><TD><FONT>{def_player}</FONT></TD>"
            f"<TD><FONT>{assignment}</FONT></TD><TD ALIGN=LEFT><FONT>+++</FONT></TD></TR>"
        )
    return (
        f"<TR><TD ALIGN=LEFT BGCOLOR=#FFFFFF><FONT COLOR=#1A4A8B>{text}<BR>"
        f"<TABLE BORDER=0 WIDTH=100%><TR><TD ALIGN=CENTER><FONT>OFFENSE</FONT></TD>"
        f"<TD COLSPAN=2 ALIGN=CENTER><FONT>{off_formation}</FONT></TD>"
        f"<TD ALIGN=CENTER><FONT>DEFENSE</FONT></TD>"
        f"<TD COLPAN=2 ALIGN=CENTER><FONT>{def_formation}</FONT></TD></TR>"
        + "".join(cells)
        + "</TABLE></FONT></TD></TR>\n"
    )


def _note(text):
    return f"<TR><TD ALIGN=LEFT BGCOLOR=#FFF4CC><FONT COLOR=#000066>{text}</FONT></TD></TR>\n"


CLE_OFFENSE = [
    QB_ROW,
    ("X(SE) A.Price", "Secondary, 1 Out (5-8)"),
    ("TE E.Stone", "Primary, 4 Curl (9-12)"),
    ("Z(FL) B.Cole", "Outlet, 9 Fade (27-39)"),
    ("RB D.Lane", "Outlet, F Flat (0-4)"),
    *LINEMEN,
    ("FB P.Hart", ""),
]
CLE_RUN = [QB_ROW, ("X(SE) A.Price", ""), ("TE E.Stone", ""), ("Z(FL) B.Cole", ""),
           ("RB D.Lane", "Ball Carrier"), *LINEMEN, ("FB P.Hart", "")]
BUF_OFFENSE = [
    ("QB R.Dunn", ""),
    ("X(SE) J.Banks", "Primary, 2 Slant (5-8)"),
    ("TE G.Moor", "Secondary, 0 Dig (0-4)"),
    ("Z(FL) C.Vann", "Outlet, 7 Corner (19-26)"),
    ("RB T.Jones", "Outlet, S Screen (S)"),
    *LINEMEN,
    ("FB E.Ray", ""),
]

OPP_DEF = "43 Under, Regular Personnel, Cover-2"
OUR_COVER_2 = "43 Under, Regular Personnel, Cover-2"

GAME = (
    "<HTML><BODY><TABLE BORDER=0 CELLSPACING=1 WIDTH=98%>\n"
    + _note("Played in Cleveland, OH, weather: 70 degrees, fair, calm.")
    + _note("Buffalo won the toss and elected to receive.")
    + _note("Start of first quarter.")
    + _note(" (1Q: 15:00) Kim Fox kicked off 60 yards from the CLE35. Touchback.")
    # 0: Cleveland completes a pass, with yards after the catch.
    + _play("1-10-CLE20 (1Q: 11:06) Sam Ortiz pass completed to TE Eli Stone for 12 yards. "
            "Stone gained 5 yards after the catch. Tackled by S X Def9.",
            "113 Personnel, Weak formation", OPP_DEF, CLE_OFFENSE, _opponent_defense())
    # A pre-snap penalty: a row with no personnel table, removed by the play filter.
    + _note("2-17-CLE43 (1Q: 10:50) PENALTY: G Al Bond of Cleveland was called for a False Start.")
    # 1: Cleveland incompletion.
    + _play("2-8-CLE32 (1Q: 10:40) Sam Ortiz pass fell incomplete, intended for WR Al Price. "
            "CB X Def7 defended the pass.",
            "113 Personnel, Weak formation", OPP_DEF, CLE_OFFENSE, _opponent_defense())
    # 2: Cleveland run.
    + _play("3-8-CLE32 (1Q: 10:02) Dan Lane ran inside the left guard for 3 yards.",
            "113 Personnel, I formation", OPP_DEF, CLE_RUN, _opponent_defense())
    + _note("End of first quarter.")
    # 3: Buffalo completes a slant against Cleveland's Cover-2.
    + _play("1-10-BUF25 (2Q: 09:00) Ray Dunn pass completed to WR Joe Banks for 8 yards. "
            "Tackled by CB Kyle Ward.",
            "113 Personnel, Weak formation", OUR_COVER_2, BUF_OFFENSE, _defense())
    # 4: Cleveland sacks the Buffalo QB.
    + _play("2-2-BUF33 (2Q: 08:30) Ray Dunn sacked by DE Lou Moss for a loss of 7 yards.",
            "113 Personnel, Weak formation", OUR_COVER_2, BUF_OFFENSE, _defense())
    # 5: Buffalo drop.
    + _play("3-9-BUF26 (2Q: 08:00) Ray Dunn pass was dropped by WR Joe Banks.",
            "113 Personnel, Weak formation", OUR_COVER_2, BUF_OFFENSE, _defense())
    # 6: Buffalo completion for no gain against a Cover-1 call with FOF8's Buzz modifier.
    + _play("1-10-BUF40 (3Q: 12:00) Ray Dunn pass completed to WR Joe Banks for no gain.",
            "113 Personnel, Weak formation", "43 Under, Regular Personnel, Cover-1, Buzz", BUF_OFFENSE,
            _defense({"RCB": "Man-to-Man", "LCB": "Man-to-Man"}))
    + _note("Final Score: Cleveland Browns 17, Buffalo Bills 9")
    + "</TABLE></BODY></HTML>\n"
)


def _write_league(base):
    leaguedata = base / "leaguedata" / "SFL00004"
    pd.DataFrame([
        {"Player_ID": "1", "First_Name": "Sam", "Last_Name": "Ortiz"},
        {"Player_ID": "2", "First_Name": "Ray", "Last_Name": "Dunn"},
        {"Player_ID": "3", "First_Name": "Dan", "Last_Name": "Lane"},
    ]).to_csv(leaguedata / "player_information.csv", index=False)
    pd.DataFrame([
        {"Player_ID": "1", "Team": "30"},
        {"Player_ID": "2", "Team": "3"},
        {"Player_ID": "3", "Team": "30"},
    ]).to_csv(leaguedata / "player_record.csv", index=False)
    pd.DataFrame([
        {"Team": 3, "Home_City": "Buffalo"},
        {"Team": 30, "Home_City": "Cleveland"},
    ]).to_csv(leaguedata / "team_information.csv", index=False)
    (base / "leagues" / "SFL00004" / "lastboxlog.html").write_text(GAME, encoding="utf-8")


@pytest.fixture
def processed_game(in_temp_cwd, temp_data_root, output_widget):
    _write_league(temp_data_root)
    service = FrontOfficeFootballService(str(temp_data_root))
    service.iterate_through_gamelog(OUR_TEAM, output_widget)
    return output_widget.messages


def _pass_defense():
    return pd.read_csv("pass_def_in_game.csv", keep_default_na=False)


def test_real_format_sentences_parse():
    assert parse_intended_receiver(
        "3-10-BUF39 (1Q: 09:31) Erik Styles pass fell incomplete, intended for TE Reuben Doan. ") == "Doan"
    assert parse_intended_receiver(
        "2-13-CLE38 (1Q: 01:16) Rob Hunt pass was thrown incomplete, intended for WR Eric Stone. ") == "Stone"
    assert parse_intended_receiver(
        "2-10-BUF44 (2Q: 07:16) Rob Hunt pass was intended for TE Don Cobb and was intercepted "
        "by S Brad Boyer at the BUF08.") == "Cobb"
    assert parse_intended_receiver(
        "3-10-BUF08 (2Q: 06:21) Jo Allen pass was blocked at the line, intended for WR Amir Owens. ") == "Owens"
    assert parse_intended_receiver("2-10-BUF08 (2Q: 06:28) Jo Allen pass was dropped by TE Jorge Bridges.") == "Bridges"
    assert parse_intended_receiver("1-10-BUF20 (1Q: 09:14) Jo Allen scrambled for 14 yards.") is None
    assert parse_completion(
        "1-10-CLE20 (1Q: 11:06) Rob Hunt pass completed to TE Erik Styles for 41 yards. "
        "Styles gained 35 yards after the catch.") == (41, 35)
    assert parse_completion("1-10-BUF20 (1Q: 09:14) Jo Allen pass completed to WR Amir Owens for -2 yards.") == (-2, 0)
    assert parse_completion("1-10-BUF40 (3Q: 12:00) Ray Dunn pass completed to WR Joe Banks for no gain.") == (0, 0)
    # A three-word name shifts every word position; the yardage is still found.
    assert parse_completion(
        "1-10-DET30 (1Q: 08:00) Jo Goff pass completed to WR Amon-Ra St. Brown for 1 yard. "
        "St. Brown gained 1 yard after the catch.") == (1, 1)
    assert coverage_call("43 Under, Regular Personnel, Cover-1, Buzz") == "Cover-1, Buzz"
    assert coverage_call("True 34, Nickel Personnel, Press-2") == "Press-2"


def test_every_play_lines_up_with_its_personnel_table(processed_game):
    # Seven plays have personnel tables; the other rows are filtered out.
    assert sum(m.startswith("Processing play") for m in processed_game) == 7
    assert not [m for m in processed_game if m.startswith("Error at play")]


def test_our_pass_plays_record_receivers(processed_game):
    receivers = pd.read_csv("receivers_in_game.csv")
    assert len(receivers) == 8  # four routes on each of the two pass plays
    targeted = receivers[receivers["Targeted?"] == 1]
    assert targeted["Player Name"].tolist() == ["E.Stone", "A.Price"]
    stone = targeted.iloc[0]
    assert (stone["Caught?"], stone["Yards"], stone["YAC"], stone["Passer"]) == (1, 12, 5, "Ortiz")
    assert targeted.iloc[1]["Caught?"] == 0
    assert receivers.columns.get_loc("Offensive Formation") == receivers.columns.get_loc("Route") + 1
    assert set(receivers["Offensive Formation"]) == {"113 Personnel, Weak formation"}


def test_receiver_summary_has_yards_per_formation(processed_game):
    summary = Path("receivers_pivot_summary.csv").read_text(encoding="utf-8")
    # One 12-yard completion and one incompletion, both from the same formation.
    assert summary.split("Pivot Table - Yards Per Formation\n")[1].splitlines() == [
        "Offensive Formation,Total Receiving Yards,Total Targets,Yards Per Target",
        '"113 Personnel, Weak formation",12,2,6.0',
    ]


def test_opponent_completion_credits_the_covering_defender(processed_game):
    row = _pass_defense().iloc[0]
    assert (row["Player Name"], row["Position"], row["Receiver"], row["Route"]) == (
        "K.Ward", "RCB", "X(SE)", "2 Slant (5-8)")
    assert (row["Caught?"], row["Yards"]) == (1, 8)


def test_sack_credits_the_pass_rusher(processed_game):
    rush = pd.read_csv("pass_rush_success_rate.csv")
    sack = rush[rush["Play Index"] == 4]
    assert sack[sack["Pass Rush Success"] == 1]["Defender Name"].tolist() == ["L.Moss"]
    assert set(sack["Defender Name"]) == {"L.Moss", "A.Rubio", "N.Ogle", "R.Scott"}


def test_dropped_pass_is_not_credited_to_a_defender(processed_game):
    # A drop is on the receiver, so it writes no pass defense row: only the two
    # completions (plays 3 and 6) are in the file.
    pass_defense = _pass_defense()
    assert len(pass_defense) == 2
    assert pass_defense["Caught?"].tolist() == [1, 1]


def test_buzz_modifier_uses_the_coverage_it_follows(processed_game):
    # "Cover-1, Buzz" is Cover-1 with FOF8's Buzz modifier: the X is the RCB's man.
    buzz = _pass_defense()
    buzz = buzz[buzz["Formation"].str.contains("Buzz")]
    assert len(buzz) == 1
    row = buzz.iloc[0]
    assert (row["Player Name"], row["Position"], row["Coverage"]) == ("K.Ward", "RCB", "Man-to-Man")
    assert (row["Caught?"], row["Yards"]) == (1, 0)  # completed for no gain


def test_pass_defense_summary(processed_game):
    with open("pass_def_pivot_summary.csv", encoding="utf-8") as f:
        summary = f.read().split("\n\n")
    assert summary[0].startswith("Pivot Table - Pass Defense Per Defender")
    assert summary[1].startswith("Pivot Table - Pass Defense Per Coverage")
    per_defender = summary[0].splitlines()
    assert per_defender[1] == ("Defender Name,Targets,Completions Allowed,Yards Allowed,"
                               "Completion Rate Allowed,Yards Per Target")
    # K.Ward was the primary defender on both completions: 8 yards and 0 yards.
    assert per_defender[2] == "K.Ward,2,2,8,1.0,4.0"
    assert "Cover-1, Buzz,1,1,0,1.0,0.0" in summary[1] or '"Cover-1, Buzz",1,1,0,1.0,0.0' in summary[1]


def _snapshot():
    return {path.name: path.read_text(encoding="utf-8") for path in Path().glob("*.csv")}


def _run(base, output_widget, team=OUR_TEAM):
    FrontOfficeFootballService(str(base)).iterate_through_gamelog(team, output_widget)


def test_team_that_did_not_play_writes_nothing(in_temp_cwd, temp_data_root, output_widget):
    _write_league(temp_data_root)
    teams = temp_data_root / "leaguedata" / "SFL00004" / "team_information.csv"
    teams.write_text(teams.read_text() + "0,Arizona\n")
    # An Arizona player shares his name with Cleveland's quarterback.
    leaguedata = teams.parent
    for name, row in (("player_information.csv", "9,Sam,Ortiz\n"), ("player_record.csv", "9,0\n")):
        with open(leaguedata / name, "a", encoding="utf-8") as f:
            f.write(row)

    _run(temp_data_root, output_widget, "Arizona")

    assert _snapshot() == {}
    # The team is checked before any play is filtered, so this is the only message.
    assert len(output_widget.messages) == 1
    assert "Arizona did not play" in output_widget.messages[0]


def test_second_run_is_appended_and_its_plays_counted_separately(processed_game, temp_data_root, output_widget):
    first = _snapshot()

    _run(temp_data_root, output_widget)

    second = _snapshot()
    for name in ("receivers_in_game.csv", "pass_rush_success_rate.csv", "pass_def_in_game.csv"):
        header, rows = first[name].split("\n", 1)
        assert second[name] == header + "\n" + rows + rows
    # Play 4 was the sack, plays 3, 5 and 6 were not: 1 of 4 per run.
    assert "No,1,4,0.25" in first["defensive_pass_rush_pivot_summary.csv"]
    assert "No,2,8,0.25" in second["defensive_pass_rush_pivot_summary.csv"]
    assert "L.Moss,2,8,0.25" in second["defensive_pass_rush_pivot_summary.csv"]


@pytest.mark.parametrize("name", ["pass_rush_success_rate.csv", "pass_def_pivot_summary.csv"])
def test_locked_report_stops_the_run_before_anything_is_written(
        processed_game, temp_data_root, output_widget, name):
    before = _snapshot()
    Path(name).chmod(0o444)  # refuses writes, as Windows does while Excel has the file open
    try:
        _run(temp_data_root, output_widget)
    finally:
        Path(name).chmod(0o644)

    assert _snapshot() == before
    assert name in output_widget.messages[-1]
    assert "Close" in output_widget.messages[-1]


def test_report_with_old_columns_stops_the_run_before_anything_is_written(
        in_temp_cwd, temp_data_root, output_widget):
    _write_league(temp_data_root)
    Path("receivers_in_game.csv").write_text("Player Name,Position\nA.Price,TE\n", encoding="utf-8")
    before = _snapshot()

    _run(temp_data_root, output_widget)

    assert _snapshot() == before
    assert "receivers_in_game.csv" in output_widget.messages[-1]
    assert "different columns" in output_widget.messages[-1]


def test_report_saved_by_excel_with_a_byte_order_mark_is_accepted(processed_game, temp_data_root, output_widget):
    report = Path("receivers_in_game.csv")
    report.write_text(report.read_text(encoding="utf-8"), encoding="utf-8-sig")

    _run(temp_data_root, output_widget)

    assert output_widget.messages[-1] == "Finished processing all plays."


CLOCK = "1-10-CLE20 (1Q: 11:06) "


@pytest.mark.parametrize("name,last_name", [
    ("K. J. Hill", "Hill"),
    ("A.J. Rubble", "Rubble"),
    ("Amon-Ra St. Brown", "Brown"),
    ("Von der Ahe", "Ahe"),
    ("Ryan O'Neill", "O'Neill"),
    ("Mike Pittman Jr.", "Pittman Jr."),
    ("Bob Griffin III", "Griffin III"),
])
@pytest.mark.parametrize("sentence", [
    "Sam Ortiz pass completed to WR {} for 12 yards. Tackled by CB Kyle Ward.",
    "Sam Ortiz pass completed to WR {} for no gain.",
    "Sam Ortiz pass fell incomplete, intended for WR {}. CB Kyle Ward defended the pass.",
    "Sam Ortiz pass was intended for WR {} and was intercepted by S Brad Boyer at the BUF08.",
    "Sam Ortiz pass was dropped by WR {}.",
])
def test_receiver_names_of_any_shape_parse(sentence, name, last_name):
    # A name ending in "Jr." is written both with and without a second period.
    assert parse_intended_receiver(CLOCK + sentence.format(name)) == last_name
    assert parse_intended_receiver(CLOCK + sentence.format(name).replace("..", ".")) == last_name


@pytest.mark.parametrize("name", ["DeAndre Smith", "K. J. Hill", "Jo-Jo O'Neill", "Seth Van Pelt", "Bob Griffin III"])
@pytest.mark.parametrize("action", [
    "pass completed to TE Eli Stone for 12 yards.", "ran inside the left guard for 3 yards.",
    "scrambled for 4 yards.", "sacked by DE Lou Moss for a loss of 7 yards.",
])
def test_ball_carrier_names_of_any_shape_parse(temp_data_root, name, action):
    assert GameService(str(temp_data_root)).get_player_name_from_play(f"{CLOCK}{name} {action}") == name


def test_long_names_are_recorded_for_passer_and_receiver(in_temp_cwd, temp_data_root, output_widget):
    offense = pd.DataFrame([["OFFENSE", "113 Personnel", ""], ["X(SE) K.Hill", "Primary, 1 Out (5-8)", ""]])

    rows = GameService(str(temp_data_root)).get_receivers_from_play(
        CLOCK + "K. J. Smith pass completed to WR K. J. Hill for 12 yards.", offense, "113 Personnel", output_widget)

    assert rows == [["K.Hill", "X(SE)", "Primary", "1 Out (5-8)", "113 Personnel", 1, 1, 12, 0, "Smith"]]


@pytest.mark.parametrize("label,target,ending,doubled", [
    ("Double TE", "TE Al First", "threw into double coverage.", True),
    ("Double TE", "TE Bo Second", "threw into double coverage.", True),
    # With two tight ends the label fits both; the play text says the target was not the one doubled.
    ("Double TE", "TE Al First", "threw away from the double coverage.", False),
    ("Double TE", "TE Bo Second", "threw away from the double coverage.", False),
    ("Double SLOT", "WR Cy Third", "threw into double coverage.", True),
    ("Double SLOT", "TE Al First", "threw away from the double coverage.", False),
])
def test_double_team_labels_from_the_play_table(
        in_temp_cwd, temp_data_root, output_widget, label, target, ending, doubled):
    offense = pd.DataFrame([
        ["OFFENSE", "122 Personnel, I formation", ""],
        ["TE A.First", "Primary, 1 Out (5-8)", ""],
        ["TE B.Second", "Secondary, 1 Out (5-8)", ""],
        ["SLOT C.Third", "Outlet, 1 Out (5-8)", ""],
    ])
    defense = pd.DataFrame([
        ["SS M.Hale", "Man-to-Man", ""], ["NB N.Back", "Man-to-Man", ""], ["FS B.Boyer", label, ""]])

    GameService(str(temp_data_root)).get_pass_defenders_from_play(
        "43 Under, Nickel Personnel, Man to Man",
        f"{CLOCK}Sam Ortiz pass completed to {target} for 8 yards. The quarterback {ending}",
        defense, output_widget, offense)

    row = _pass_defense().iloc[0]
    assert (row["DC Player Name"] == "B.Boyer") is doubled


@pytest.mark.parametrize("te_defender,other,primary,double", [
    # He doubled somebody else, and nobody else had the tight end.
    ("Double X(SE)", "Deep Zone", ("", "", "Uncovered (SS Double X(SE))"), ("", "", "")),
    # He doubled the tight end: the double team columns name him, and he is not also the primary.
    ("Double TE", "Deep Zone", ("", "", "Double Coverage Receiver"), ("SS", "M.Hale", "Double Coverage Receiver")),
    # The primary was busy elsewhere: the player doubling the tight end stays the double.
    ("Double X(SE)", "Double TE", ("", "", "Double Coverage Receiver"), ("FS", "B.Boyer", "Double Coverage Receiver")),
    ("Blitz Passer", "Double TE", ("", "", "Double Coverage Receiver"), ("FS", "B.Boyer", "Double Coverage Receiver")),
    # A normal primary is still credited next to the double.
    ("Man-to-Man", "Double TE", ("SS", "M.Hale", "Man-to-Man"), ("FS", "B.Boyer", "Double Coverage Receiver")),
])
def test_doubling_defender_is_only_ever_the_double(
        in_temp_cwd, temp_data_root, output_widget, te_defender, other, primary, double):
    offense = pd.DataFrame([["OFFENSE", "113 Personnel, I formation", ""], ["TE A.First", "Primary, 1 Out (5-8)", ""]])
    defense = pd.DataFrame([["SS M.Hale", te_defender, ""], ["FS B.Boyer", other, ""]])

    GameService(str(temp_data_root)).get_pass_defenders_from_play(
        "43 Under, Nickel Personnel, Man to Man", CLOCK + "Sam Ortiz pass completed to TE Al First for 8 yards.",
        defense, output_widget, offense)

    row = _pass_defense().iloc[0]
    assert (row["Position"], row["Player Name"], row["Coverage"]) == primary
    assert (row["DC Position"], row["DC Player Name"], row["DC Coverage"]) == double


@pytest.mark.parametrize("call,route,te_defender,mlb,primary,double", [
    # The MLB's short zone helps inside on a dig, slant or curl.
    ("Cover-1, Buzz", "0 Dig (0-4)", "Man-to-Man", "Short Zone", "M.Hale", "L.Mack"),
    ("Cover-1, Buzz", "2 Slant (5-8)", "Man-to-Man", "Short Zone", "M.Hale", "L.Mack"),
    ("Cover-1, Buzz", "4 Curl (9-12)", "Man-to-Man", "Short Zone", "M.Hale", "L.Mack"),
    # Only from a short zone: otherwise he was busy elsewhere.
    ("Cover-1, Buzz", "0 Dig (0-4)", "Man-to-Man", "Man-to-Man", "M.Hale", ""),
    ("Cover-1, Buzz", "0 Dig (0-4)", "Man-to-Man", "Blitz Passer", "M.Hale", ""),
    # The man defender blitzed, so the MLB was the only one on him.
    ("Cover-1, Buzz", "0 Dig (0-4)", "Blitz Passer", "Short Zone", "L.Mack", ""),
    # Other routes and calls are unchanged.
    ("Cover-1, Buzz", "1 Out (5-8)", "Man-to-Man", "Short Zone", "M.Hale", ""),
    ("Cover-1, Buzz", "6 Deep In (13-18)", "Man-to-Man", "Short Zone", "M.Hale", "B.Boyer"),
    ("Cover-1", "0 Dig (0-4)", "Man-to-Man", "Short Zone", "M.Hale", ""),
    ("Press-1", "0 Dig (0-4)", "Bump and Run", "Short Zone", "M.Hale", ""),
    # Press-1 follows the same rule.
    ("Press-1, Buzz", "0 Dig (0-4)", "Bump and Run", "Short Zone", "M.Hale", "L.Mack"),
    ("Press-1, Buzz", "0 Dig (0-4)", "Bump and Run", "Bump and Run", "M.Hale", ""),
])
def test_buzz_mlb_doubles_short_inside_routes(
        in_temp_cwd, temp_data_root, output_widget, call, route, te_defender, mlb, primary, double):
    offense = pd.DataFrame([["OFFENSE", "221 Personnel, Pro formation", ""], ["TE A.First", f"Primary, {route}", ""]])
    defense = pd.DataFrame([["SS M.Hale", te_defender, ""], ["MLB L.Mack", mlb, ""], ["FS B.Boyer", "Deep Zone", ""]])

    GameService(str(temp_data_root)).get_pass_defenders_from_play(
        f"43 Under, Regular Personnel, {call}", CLOCK + "Sam Ortiz pass completed to TE Al First for 5 yards.",
        defense, output_widget, offense)

    row = _pass_defense().iloc[0]
    assert (row["Player Name"], row["DC Player Name"]) == (primary, double)


def test_helper_who_doubled_another_receiver_is_not_a_double(
        in_temp_cwd, monkeypatch, temp_data_root, output_widget):
    service = GameService(str(temp_data_root))
    monkeypatch.setattr(service, "get_coverage_assignment",
                        lambda *_: type("Rules", (), {"assign": lambda self: ("SS", "FS")})())
    offense = pd.DataFrame([["OFFENSE", "113 Personnel, I formation", ""], ["TE A.First", "Primary, 1 Out (5-8)", ""]])
    defense = pd.DataFrame([["SS M.Hale", "Man-to-Man", ""], ["FS B.Boyer", "Double X(SE)", ""]])

    service.get_pass_defenders_from_play(
        "43 Under, Nickel Personnel, Man to Man", CLOCK + "Sam Ortiz pass completed to TE Al First for 8 yards.",
        defense, output_widget, offense)

    row = _pass_defense().iloc[0]
    assert (row["Player Name"], row["DC Player Name"]) == ("M.Hale", "")


HOLDING = "PENALTY: G Al Bond of Cleveland was called for Offensive Holding. "
UNSPORTSMANLIKE = "PENALTY: C Bo Park of Cleveland was called for Unsportsmanlike Conduct. "
ROUGHNESS = "PENALTY: CB Cy Dunn of Buffalo was called for Unnecessary Roughness. "
FACE_MASK = "PENALTY: DE Cy Dunn of Buffalo was called for an Intentional Face Mask. "
DECLINED = "The penalty was declined. "


@pytest.mark.parametrize("penalties,cancelled", [
    ("", False),
    (HOLDING, True),
    (HOLDING + DECLINED, False),
    # Enforced after the play, so the play itself stands.
    (UNSPORTSMANLIKE, False),
    (ROUGHNESS, False),
    (FACE_MASK, False),
    (ROUGHNESS + HOLDING, True),
    (UNSPORTSMANLIKE + HOLDING, True),
    (HOLDING + DECLINED + UNSPORTSMANLIKE, False),
    (HOLDING + DECLINED + HOLDING, True),
])
def test_which_penalties_cancel_the_play(temp_data_root, penalties, cancelled):
    play = CLOCK + "Sam Ortiz pass completed to TE Eli Stone for 12 yards. " + penalties
    assert GameService(str(temp_data_root)).is_accepted_penalty_play(play) is cancelled


def _run_game(base, output_widget, game):
    _write_league(base)
    (base / "leagues" / "SFL00004" / "lastboxlog.html").write_text(game, encoding="utf-8")
    _run(base, output_widget)


@pytest.mark.parametrize("penalty", [UNSPORTSMANLIKE, ROUGHNESS, FACE_MASK])
def test_catch_before_an_after_the_play_penalty_is_recorded(
        in_temp_cwd, temp_data_root, output_widget, penalty):
    text = "Stone gained 5 yards after the catch. "
    assert GAME.count(text) == 1

    _run_game(temp_data_root, output_widget, GAME.replace(text, text + penalty))

    receivers = pd.read_csv("receivers_in_game.csv")
    assert receivers["Yards"].sum() == 12


@pytest.mark.parametrize("sentence", [
    "Sam Ortiz pass completed to TE Eli Stone for 2 yards. The two-point conversion succeeded.",
    "Sam Ortiz dropped to one knee.",
    "Sam Ortiz spiked the ball to stop the clock.",
    "Kim Fox punted 40 yards.",
    "Kim Fox attempted a 44 yard field goal and missed wide to the left.",
])
def test_uncounted_play_with_a_personnel_table_does_not_shift_later_plays(
        processed_game, temp_data_root, output_widget, sentence):
    def reports():
        frames = [pd.read_csv(name, keep_default_na=False) for name in (
            "receivers_in_game.csv", "pass_rush_success_rate.csv", "pass_def_in_game.csv")]
        return [frame.drop(columns="Play Index", errors="ignore").values.tolist() for frame in frames]

    expected = reports()
    for path in Path().glob("*.csv"):
        path.unlink()
    first_play = GAME.index("<TR><TD ALIGN=LEFT BGCOLOR=#FFFFFF>")
    uncounted = _play("1-10-CLE20 (1Q: 11:30) " + sentence, "113 Personnel, Weak formation", OPP_DEF,
                      CLE_OFFENSE, _opponent_defense())

    _run_game(temp_data_root, output_widget, GAME[:first_play] + uncounted + GAME[first_play:])

    assert reports() == expected
