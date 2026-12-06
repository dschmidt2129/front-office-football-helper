import pandas as pd

from settings import league_data_file

class player_service:

    def __init__(self, path):
        # cache the dataframes once instead of re‑reading every time
        self.path = path
        self._player_info = None
        self._player_record = None

    def _load_player_info(self, path=None):
        if path is None:
            path = self.path
        if self._player_info is None:
            self._player_info = pd.read_csv(league_data_file(path, "player_information.csv"), dtype=str)
        return self._player_info

    def _load_player_record(self, path=None):
        if path is None:
            path = self.path
        if self._player_record is None:
            self._player_record = pd.read_csv(league_data_file(path, "player_record.csv"), dtype=str)
        return self._player_record

    def get_player_id(self, player_name, path=None, team_id=None):
        """
        Return a matching Player_ID. If team_id is supplied,
        narrow candidates to that team. Returns None when no match.
        """
        if path is None:
            path = self.path
        first, last = (player_name.split(' ', 1) + [""])[:2]
        info = self._load_player_info(path)
        candidates = info[(info.First_Name == first) & (info.Last_Name == last)]
        if candidates.empty:
            return None

        # prefer explicit team_id if provided
        record = self._load_player_record(path)
        if team_id is not None:
            rec = record[record.Player_ID.isin(candidates.Player_ID) & (record.Team == str(team_id))]
            if not rec.empty:
                return rec.Player_ID.iloc[0]
            else:
                return None

        # fall back to first candidate
        return candidates.Player_ID.iloc[0]