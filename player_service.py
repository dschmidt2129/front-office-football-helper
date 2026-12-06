import pandas as pd

from settings import league_data_file


class PlayerService:

    def __init__(self, path):
        # The league CSVs are read once and cached.
        self.path = path
        self._player_info = None
        self._player_record = None

    def load_player_info(self):
        if self._player_info is None:
            self._player_info = pd.read_csv(league_data_file(self.path, "player_information.csv"), dtype=str)
        return self._player_info

    def load_player_record(self):
        if self._player_record is None:
            self._player_record = pd.read_csv(league_data_file(self.path, "player_record.csv"), dtype=str)
        return self._player_record

    def get_player_id(self, player_name, team_id=None):
        """
        Return a matching Player_ID. If team_id is supplied,
        narrow candidates to that team. Returns None when no match.
        """
        first, last = (player_name.split(' ', 1) + [""])[:2]
        info = self.load_player_info()
        candidates = info[(info.First_Name == first) & (info.Last_Name == last)]
        if candidates.empty:
            return None

        if team_id is not None:
            record = self.load_player_record()
            rec = record[record.Player_ID.isin(candidates.Player_ID) & (record.Team == str(team_id))]
            return rec.Player_ID.iloc[0] if not rec.empty else None

        # fall back to first candidate
        return candidates.Player_ID.iloc[0]
