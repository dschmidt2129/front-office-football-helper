import logging
import os
import re

import pandas as pd
from player_service import PlayerService
from settings import league_data_file

logger = logging.getLogger(__name__)

# Two franchises share New York and Los Angeles, and team_information.csv gives only the
# city. The team picker names them "City (Nickname)"; each nickname maps to the conference
# that team plays in, and standings.csv says which conference each team id is in.
SHARED_CITY_CONFERENCES = {'Giants': 'NC', 'Jets': 'AC', 'Rams': 'NC', 'Chargers': 'AC'}

TEAM_LABEL = re.compile(r'^(?P<city>.*?)\s*(?:\((?P<nickname>[^)]+)\))?$')


class TeamService:
    def __init__(self, path):
        self.path = path
        self._team_info = None
        self._team_ids_by_city = None
        self._conference_by_team = None
        self._roster_name_index = None
        # Player lookups and the cached player CSVs are shared through one PlayerService.
        self.ps = PlayerService(path)

    def _load_team_info(self):
        if self._team_info is None:
            self._team_info = pd.read_csv(league_data_file(self.path, "team_information.csv"))
        return self._team_info

    def _normalize_player_name(self, player_name):
        return " ".join(str(player_name).strip().split()).lower()

    def _build_team_lookup(self):
        if self._team_ids_by_city is not None:
            return
        self._team_ids_by_city = {}
        for _, row in self._load_team_info().iterrows():
            city = str(row.get('Home_City', '')).strip()
            team_id = row.get('Team')
            if city and pd.notna(team_id):
                self._team_ids_by_city.setdefault(city, []).append(int(team_id))

    def _conferences(self):
        # {team id: 'AC' or 'NC'} from the latest season in standings.csv.
        if self._conference_by_team is None:
            self._conference_by_team = {}
            standings_file = league_data_file(self.path, "standings.csv")
            if os.path.isfile(standings_file):
                standings = pd.read_csv(standings_file)
                latest = standings[standings['Year'] == standings['Year'].max()]
                for _, row in latest.iterrows():
                    self._conference_by_team[int(row['Team'])] = str(row['Division']).split()[0]
            else:
                logger.warning("No standings.csv, so teams sharing a city cannot be told apart: %s",
                               standings_file)
        return self._conference_by_team

    def _build_roster_lookup(self):
        if self._roster_name_index is not None:
            return
        player_info = self.ps.load_player_info()
        player_record = self.ps.load_player_record()

        merged = player_record[['Player_ID', 'Team']].merge(
            player_info[['Player_ID', 'First_Name', 'Last_Name']],
            on='Player_ID',
            how='inner'
        )

        self._roster_name_index = {}
        for _, row in merged.iterrows():
            team_id = str(row['Team']).strip()
            full_name = f"{str(row['First_Name']).strip()} {str(row['Last_Name']).strip()}"
            normalized_name = self._normalize_player_name(full_name)
            if not team_id or not normalized_name:
                continue
            self._roster_name_index[(team_id, normalized_name)] = row['Player_ID']

    def get_team_id(self, team):
        """The team id for a team picker label: "Cleveland" or, for a shared city, "New York (Jets)"."""
        self._build_team_lookup()
        label = TEAM_LABEL.match(str(team).strip())
        city, nickname = label.group('city'), label.group('nickname')
        team_ids = self._team_ids_by_city.get(city, [])
        if len(team_ids) == 1:
            return team_ids[0]
        if len(team_ids) > 1 and nickname in SHARED_CITY_CONFERENCES:
            conference = SHARED_CITY_CONFERENCES[nickname]
            matches = [team_id for team_id in team_ids if self._conferences().get(team_id) == conference]
            if len(matches) == 1:
                return matches[0]
        logger.warning("No team found for: %s", team)
        return None

    def check_if_in_roster(self, player_name, team_name):
        """
        Return True only if player_name appears on the given team's roster.
        Uses PlayerService.get_player_id with a resolved team_id to disambiguate duplicates.
        """
        team_id = self.get_team_id(team_name)
        if team_id is None:
            return False
        self._build_roster_lookup()
        if (str(team_id), self._normalize_player_name(player_name)) in self._roster_name_index:
            return True
        # Fallback for any unexpected edge cases not covered by the cache key shape.
        return self.ps.get_player_id(player_name, team_id=team_id) is not None
