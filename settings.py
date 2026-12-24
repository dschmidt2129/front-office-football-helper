"""Shared settings for the FOF8 helper."""
import os
import sys

# The league whose files are read, under <FOF8 folder>/leaguedata/ and <FOF8 folder>/leagues/.
LEAGUE_ID = 'SFL00004'

# Where the CSV reports are written. The packaged .exe writes next to itself, so the
# reports land in the same place however it is launched. Running from source keeps the
# current working directory.
OUTPUT_DIR = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else ''


def league_data_file(fof_path, file_name):
    return os.path.join(fof_path, 'leaguedata', LEAGUE_ID, file_name)


def league_file(fof_path, file_name):
    return os.path.join(fof_path, 'leagues', LEAGUE_ID, file_name)


def output_path(file_name):
    return os.path.join(OUTPUT_DIR, file_name) if OUTPUT_DIR else file_name
