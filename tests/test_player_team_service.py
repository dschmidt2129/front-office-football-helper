import pandas as pd

from player_service import PlayerService
from team_service import TeamService


def _write_roster_csvs(base):
    leaguedata = base / "leaguedata" / "SFL00004"
    pd.DataFrame(
        [
            {"First_Name": "John", "Last_Name": "Doe", "Player_ID": "1"},
            {"First_Name": "John", "Last_Name": "Doe", "Player_ID": "2"},
            {"First_Name": "Jane", "Last_Name": "Smith", "Player_ID": "3"},
        ]
    ).to_csv(leaguedata / "player_information.csv", index=False)
    pd.DataFrame(
        [
            {"Player_ID": "1", "Team": "30"},
            {"Player_ID": "2", "Team": "21"},
            {"Player_ID": "3", "Team": "14"},
        ]
    ).to_csv(leaguedata / "player_record.csv", index=False)
    pd.DataFrame(
        [
            {"Home_City": "Cleveland", "Team": 30},
            {"Home_City": "Philadelphia", "Team": 21},
            {"Home_City": "Miami", "Team": 14},
        ]
    ).to_csv(leaguedata / "team_information.csv", index=False)


def _write_shared_city_csvs(base, with_standings=True):
    # Two teams each in New York and Los Angeles, told apart only by conference.
    leaguedata = base / "leaguedata" / "SFL00004"
    pd.DataFrame(
        [
            {"Team": 18, "Home_City": "New York"},
            {"Team": 19, "Home_City": "New York"},
            {"Team": 23, "Home_City": "Los Angeles"},
            {"Team": 26, "Home_City": "Los Angeles"},
            {"Team": 30, "Home_City": "Cleveland"},
        ]
    ).to_csv(leaguedata / "team_information.csv", index=False)
    if with_standings:
        pd.DataFrame(
            [
                # An older season, in the other conference, must be ignored.
                {"Year": 2030, "Division": "AC East", "Team": 18},
                {"Year": 2030, "Division": "NC East", "Team": 19},
                {"Year": 2031, "Division": "NC East", "Team": 18},
                {"Year": 2031, "Division": "AC East", "Team": 19},
                {"Year": 2031, "Division": "AC West", "Team": 23},
                {"Year": 2031, "Division": "NC West", "Team": 26},
                {"Year": 2031, "Division": "AC North", "Team": 30},
            ]
        ).to_csv(leaguedata / "standings.csv", index=False)


def test_player_service_loaders_and_cache(temp_data_root):
    _write_roster_csvs(temp_data_root)
    service = PlayerService(str(temp_data_root))

    assert service.load_player_info() is service.load_player_info()
    assert service.load_player_record() is service.load_player_record()


def test_player_service_get_player_id_variants(temp_data_root):
    _write_roster_csvs(temp_data_root)
    service = PlayerService(str(temp_data_root))

    assert service.get_player_id("No Name") is None
    assert service.get_player_id("John Doe", team_id=30) == "1"
    assert service.get_player_id("John Doe", team_id=999) is None
    assert service.get_player_id("John Doe") == "1"


def test_team_service_loaders_and_id_lookup(temp_data_root):
    _write_roster_csvs(temp_data_root)
    service = TeamService(str(temp_data_root))

    team_info = service._load_team_info()
    assert not team_info.empty
    assert service._load_team_info() is team_info

    assert service.get_team_id("Cleveland") == 30
    assert service.get_team_id("Nowhere") is None


def test_team_service_reads_player_csvs_once_through_player_service(temp_data_root):
    _write_roster_csvs(temp_data_root)
    service = TeamService(str(temp_data_root))

    service.check_if_in_roster("John Doe", "Cleveland")
    service.ps.get_player_id("John Doe", team_id=30)

    # Both lookups used the PlayerService's cached frames.
    assert service.ps._player_info is not None
    assert service.ps._player_record is not None
    assert not hasattr(service, "_player_info")


def test_team_service_check_if_in_roster(temp_data_root):
    _write_roster_csvs(temp_data_root)
    service = TeamService(str(temp_data_root))

    assert service.check_if_in_roster("John Doe", "Cleveland") is True
    assert service.check_if_in_roster("John Doe", "Philadelphia") is True
    assert service.check_if_in_roster("John Doe", "Miami") is False
    assert service.check_if_in_roster("John Doe", "Unknown") is False


def test_shared_cities_resolve_by_conference(temp_data_root):
    _write_shared_city_csvs(temp_data_root)
    service = TeamService(str(temp_data_root))

    assert service.get_team_id("New York (Giants)") == 18
    assert service.get_team_id("New York (Jets)") == 19
    assert service.get_team_id("Los Angeles (Chargers)") == 23
    assert service.get_team_id("Los Angeles (Rams)") == 26
    assert service.get_team_id("Cleveland") == 30
    # A shared city with no nickname cannot be resolved.
    assert service.get_team_id("New York") is None


def test_shared_cities_unresolved_without_standings(temp_data_root):
    _write_shared_city_csvs(temp_data_root, with_standings=False)
    service = TeamService(str(temp_data_root))

    assert service.get_team_id("New York (Jets)") is None
    assert service.get_team_id("Cleveland") == 30


def test_every_team_picker_label_resolves_to_its_own_team(temp_data_root):
    # All 32 labels in the window map to 32 different team ids.
    import main

    leaguedata = temp_data_root / "leaguedata" / "SFL00004"
    cities = [label.split(" (")[0] for label in main.TEAMS]
    pd.DataFrame([{"Team": i, "Home_City": city} for i, city in enumerate(cities)]).to_csv(
        leaguedata / "team_information.csv", index=False)
    conferences = {"Giants": "NC", "Jets": "AC", "Rams": "NC", "Chargers": "AC"}
    pd.DataFrame([
        {"Year": 2031, "Division": f"{conferences.get(label[label.find('(') + 1:-1], 'AC')} East", "Team": i}
        for i, label in enumerate(main.TEAMS)
    ]).to_csv(leaguedata / "standings.csv", index=False)

    service = TeamService(str(temp_data_root))
    ids = [service.get_team_id(label) for label in main.TEAMS]
    assert ids == list(range(len(main.TEAMS)))
