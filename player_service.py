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
