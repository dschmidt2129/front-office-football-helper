import csv
import logging
import os
import re
from collections import namedtuple

import pandas as pd

from coverage_assignments import (
    Cover1Assignment,
    Cover2Assignment,
    Cover3CloudAssignment,
    Cover3SkyAssignment,
    Cover4Assignment,
    CoverageAssignments,
    ManCoverageAssignment,
    Press1Assignment,
    Press2Assignment,
    Tampa2CoverageAssignment,
)
from settings import league_file, output_path
from team_service import TeamService

logger = logging.getLogger(__name__)

# CSV reports are written as UTF-8 so pandas (which reads UTF-8) can read them back.
CSV_ENCODING = 'utf-8'

RECEIVER_HEADER = ['Player Name', 'Position', 'Route Priority', 'Route', 'Offensive Formation',
                   'Targeted?', 'Caught?', 'Yards', 'YAC', 'Passer']
PASS_RUSH_HEADER = ['Play Index', 'Defender Name', 'Defender Position', 'Defense Coverage',
                    'Formation/Coverage', 'Offensive Formation', 'Blitz', 'Blitz Occurred',
                    'Pass Rush Success']
SUMMARY_FILES = ('receivers_pivot_summary.csv', 'defensive_pass_rush_pivot_summary.csv',
                 'pass_def_pivot_summary.csv')
PASS_DEF_HEADER = ['Player Name', 'Position', 'Receiver', 'Route', 'Coverage', 'Formation',
                   'Caught?', 'Yards', 'YAC', 'DC Position', 'DC Player Name', 'DC Coverage']

# Play-table assignments in which a defender covers a receiver. Any other assignment
# (Rush Passer, Blitz Passer, Spy on QB) means he was not covering anyone, so he is never
# credited with the defense of a pass. Explicit doubles ("Double X(SE)", ...) also count.
PASS_COVERAGE_ASSIGNMENTS = ('Short Zone', 'Deep Zone', 'Man-to-Man', 'Bump and Run')


def is_pass_coverage(assignment):
    return assignment in PASS_COVERAGE_ASSIGNMENTS or assignment.startswith('Double ')


# What a defender did instead of covering, for the Coverage column of a receiver he left
# uncovered: "Uncovered (LCB blitzed)".
NOT_COVERING = {'Blitz Passer': 'blitzed', 'Rush Passer': 'rushed', 'Spy on QB': 'spied the QB'}


def uncovered(position, assignment):
    return f"Uncovered ({position} {NOT_COVERING.get(assignment, assignment)})"


# A last name as the play table ends with it: "Doan", "O'Neill", "Brown" for "St. Brown",
# "Pittman Jr.", "Griffin III".
LAST_NAME = r"(?!St\.)[\w'-]{2,}(?: (?:II|III|IV)\b| [JS]r\.)?"

# The intended receiver in every pass outcome. His name ends at "for 12 yards", "and was
# intercepted" or the end of the sentence; the period of an initial does not end it.
#   "Erik Styles pass fell incomplete, intended for TE Reuben Doan."
INTENDED_RECEIVER = re.compile(
    r"\b(?:completed to|intended for|dropped by) (?:\S+ )*?"
    rf"({LAST_NAME})(?:(?<=[JS]r\.)|(?= for\b| and was\b|\.(?:\s|$)))")
PASSER = re.compile(rf"({LAST_NAME}) pass\b")

# The player the play is about, between the game clock and what he did.
BALL_CARRIER = re.compile(r'\(\w+: \d+:\d+\) (.+?) (?:pass|ran|run|kept|sacked|scrambled|kneels)\b')

# Words that mark a dropback, for pass rush tracking.
PASS_RUSH_PHRASES = (
    'pass', 'fell incomplete', 'completed', 'intercepted', 'was thrown incomplete',
    'was blocked at the line', 'sacked', 'hurried',
)

# Pass outcomes credited to a defender in coverage. 'was dropped by' is not in this
# list, so dropped passes are not credited to a defender.
COVERAGE_PHRASES = (
    'fell incomplete', 'completed', 'intercepted', 'was thrown incomplete',
    'was blocked at the line',
)

COMPLETION_YARDS = re.compile(r'\bcompleted to\b.*?\bfor (-?\d+|no gain)\b')
YARDS_AFTER_CATCH = re.compile(r'(-?\d+) yards? after the catch')


def strip_penalty(play_result):
    # The penalty text after a play shifts nothing before it, so parse only up to it.
    penalty_at = play_result.find("PENALTY")
    return play_result[:penalty_at] if penalty_at != -1 else play_result


def parse_intended_receiver(play_result):
    # The intended receiver's last name, or None for a pass outcome this does not know.
    receiver = INTENDED_RECEIVER.search(play_result)
    return receiver.group(1) if receiver else None


def parse_completion(play_result):
    # (receiving yards, yards after the catch) for a completed pass. "for no gain" is 0.
    yards = COMPLETION_YARDS.search(play_result)
    if yards is None:
        raise ValueError(f"No completion yardage in: {play_result}")
    rec_yards = 0 if yards.group(1) == 'no gain' else int(yards.group(1))
    after_catch = YARDS_AFTER_CATCH.search(play_result)
    return rec_yards, int(after_catch.group(1)) if after_catch else 0


DEEP_ROUTES = CoverageAssignments.DEEP_INSIDE_ROUTES + CoverageAssignments.DEEP_OUTSIDE_ROUTES
NO_DEFENDER = ('', '', '')


def promote_deep_zone_on_deep_route(route, primary, double):
    # The coverage call names an underneath defender as primary and the deep safety as
    # the double. If the play table shows the underneath defender sitting in a short zone
    # while the receiver ran a deep route, he only passed the receiver on: the deep zone
    # defender is the one covering him. Each argument and the result is a tuple of
    # (position, name, coverage type); an empty double is ('', '', '').
    if route in DEEP_ROUTES and primary[2] == 'Short Zone' and double[2] == 'Deep Zone':
        return double, NO_DEFENDER
    return primary, double


def promote_short_zone_on_short_route(route, primary, double, deep_zone_underneath=frozenset()):
    # The mirror case: on a short route the defender in the short zone is the one covering
    # the receiver, not a deep zone defender over the top. Defenders in
    # deep_zone_underneath (the Tampa-2 MLB) cover short routes by design and are kept.
    if (route in CoverageAssignments.SHORT_ROUTES and primary[2] == 'Deep Zone'
            and primary[0] not in deep_zone_underneath and double[2] == 'Short Zone'):
        return double, NO_DEFENDER
    return primary, double


def find_zone_defender(defensive_play_personnel, candidates, zone):
    # The first candidate position the play table shows in the given zone ('Deep Zone'
    # or 'Short Zone'), as (position, name, zone), or None if none of them played it.
    in_zone = defensive_play_personnel[defensive_play_personnel['Assignment'] == zone]
    for position in candidates:
        row = in_zone[in_zone['Position'] == position]
        if not row.empty:
            return position, str(row['Player'].iloc[0]), zone
    return None


def find_deep_zone_defender(defensive_play_personnel, candidates):
    return find_zone_defender(defensive_play_personnel, candidates, 'Deep Zone')


def find_short_zone_defender(defensive_play_personnel, candidates):
    return find_zone_defender(defensive_play_personnel, candidates, 'Short Zone')


# A receiver running a route: the play table's position (X(SE), SLOT, TE, ...), the name
# as the table writes it (J.Banks), the route priority and route, and the position code
# the coverage rules use (the 1st, 2nd and 3rd SLOT are R, S and V; the TEs Y, T and U).
Receiver = namedtuple('Receiver', 'position name priority route coverage_position')

RECEIVER_ROLES = ('Primary', 'Secondary', 'Outlet')
NUMBERED_POSITIONS = {'SLOT': ('R', 'S', 'V'), 'TE': ('Y', 'T', 'U')}


def receivers_in_play(offensive_rows):
    # The receivers running a route, in play-table order. offensive_rows is the offense
    # part of the play table without its formation row.
    seen = {position: 0 for position in NUMBERED_POSITIONS}
    receivers = []
    for i in range(len(offensive_rows)):
        role_and_route = str(offensive_rows.iloc[i, 1])
        if not any(role in role_and_route for role in RECEIVER_ROLES):
            continue
        position, name = str(offensive_rows.iloc[i, 0]).split(' ', 1)
        priority, route = role_and_route.split(',')[:2]
        coverage_position = position
        if position in NUMBERED_POSITIONS:
            codes = NUMBERED_POSITIONS[position]
            if seen[position] < len(codes):
                coverage_position = codes[seen[position]]
            seen[position] += 1
        receivers.append(Receiver(position, name, priority, route.lstrip(), coverage_position))
    return receivers


def coverage_call(def_formation):
    # The coverage part of a defensive call: "43 Under, Regular Personnel, Cover-1, Buzz"
    # gives "Cover-1, Buzz".
    parts = [part.strip() for part in str(def_formation).split(',')]
    for i, part in enumerate(parts):
        if part.endswith('Personnel'):
            return ', '.join(parts[i + 1:]) or str(def_formation)
    return str(def_formation)


def ratio_column(table, numerator, denominator, digits):
    return table.apply(
        lambda row: round(row[numerator] / row[denominator], digits) if row[denominator] > 0 else 0,
        axis=1
    )


def success_rate_table(df, index, value, labels):
    # Sum and count of a 0/1 column per index value, and their ratio.
    # labels: (index label, total label, count label, rate label)
    table = pd.pivot_table(df, index=[index], values=[value], aggfunc=['sum', 'count'],
                           fill_value=0).reset_index()
    table.columns = list(labels[:3])
    table[labels[3]] = ratio_column(table, labels[1], labels[2], 3)
    return table


def write_tables(csv_file, tables):
    # Several titled tables in one CSV file, separated by a blank line.
    with open(csv_file, 'w', newline='', encoding=CSV_ENCODING) as csvfile:
        for i, (title, table) in enumerate(tables):
            if i:
                csvfile.write('\n')
            csvfile.write(title + '\n')
            table.to_csv(csvfile, index=False, header=True)


class GameService:

    NORMALIZED_DEFENSE_COLUMNS = ('Position', 'Player', 'Assignment', 'Rating')

    def __init__(self, path):
        self.path = path
        self.ts = TeamService(path)
        self.cleaned_game_log = None      # cached cleaned log
        self._all_tables = None           # cached tables from the html file
        self.receivers_csv_file = output_path('receivers_in_game.csv')
        self.pass_rush_csv_file = output_path('pass_rush_success_rate.csv')
        self.pass_def_csv_file = output_path('pass_def_in_game.csv')

    def _load_all_tables(self):
        """read_html only once per invocation of the service."""
        if self._all_tables is None:
            # Binary mode lets pandas take the encoding from the HTML itself.
            with open(self.game_log_path(), 'rb') as f:
                self._all_tables = pd.read_html(f, keep_default_na=False)
        return self._all_tables

    def game_log_path(self):
        # The last game's box log in the FOF8 folder.
        return league_file(self.path, 'lastboxlog.html')

    def get_clean_game_result(self, output_widget):
        # Create a new play data set instead of continuously iterating through the game log
        if self.cleaned_game_log is not None:
            return self.cleaned_game_log  # Return cached cleaned game log if it exists

        game_result = self.get_game_result()[0]
        keep_indices = []
        for play_counter in range(len(game_result)):
            play_result = str(game_result.iat[play_counter, 0])
            play = play_result.split('OFFENSE')[0] # taking only the play result from the converted panda substring
            play_arr = play.split(' ')

            remove_play = (
                'kicked' in play or
                'punted' in play or
                'attempted' in play or
                'Start of' in play or
                'End of' in play or
                'two-minute' in play or
                'time out' in play or
                'Extra point' in play or
                'Played in' in play or
                'won the toss' in play or
                'won the coin toss' in play or
                'Final Score' in play or
                'False Start' in play or
                'Informal' in play or
                'dropped to one knee' in play or
                'spiked the ball' in play or
                'two-point conversion' in play or # todo: need to figure out what to do with two-point conversion
                (len(play_arr) > 3 and play_arr[3] == 'PENALTY:')
            )

            if remove_play:
                output_widget.append(f'removing unwanted play : {play}')
            else:
                keep_indices.append(play_counter)

        cleaned_game_result = game_result.iloc[keep_indices].reset_index(drop=True)
        self.cleaned_game_log = cleaned_game_result  # Cache the cleaned game log
        return cleaned_game_result

    def get_game_result(self):
        return self._load_all_tables()

    def get_offensive_play_personnel(self, index):
        # Returns the offensive play personnel from the indexed play result from the game logs
        tables = self._load_all_tables()
        try:
            return tables[index + 1].iloc[:, 0:3].copy()
        except IndexError:
            logger.warning("No offensive play personnel found for index %s", index + 1)
            return None

    def get_defensive_play_personnel(self, index):
        # Returns the defensive play personnel from the indexed play result from the game logs
        tables = self._load_all_tables()
        try:
            return tables[index + 1].iloc[:, 3:6].copy()
        except IndexError:
            logger.warning("No defensive play personnel found for index %s", index + 1)
            return None

    def get_player_name_from_play(self, play):
        ball_carrier = BALL_CARRIER.search(play)
        if ball_carrier:
            return ball_carrier.group(1)
        # Any other wording: the two words after the down and the clock.
        parts = play.split()
        if len(parts) >= 5:
            return parts[3] + ' ' + parts[4]
        return ''

    def team_played(self, team_name):
        # Whether the final score names this team's city and any play belongs to a player on
        # its roster. The roster alone is not enough: players on other teams share names.
        # Reads the unfiltered log, so it can run before the unwanted plays are removed.
        rows = [str(row) for row in self.get_game_result()[0][0]]
        final_score = next((row for row in rows if 'Final Score' in row), team_name)
        return team_name.split(' (')[0] in final_score and any(
            self.ts.check_if_in_roster(
                self.get_player_name_from_play(row.replace('Play-Action. ', '')), team_name)
            for row in rows if 'OFFENSE' in row)

    def report_problem(self):
        """Why the reports cannot be written, or None. Checked before the first play, so a
        run is added to every report or to none of them."""
        headers = {
            self.receivers_csv_file: RECEIVER_HEADER,
            self.pass_rush_csv_file: PASS_RUSH_HEADER,
            self.pass_def_csv_file: PASS_DEF_HEADER,
        }
        summaries = [output_path(name) for name in SUMMARY_FILES]
        for csv_file in filter(os.path.isfile, [*headers, *summaries]):
            try:
                # Opened for writing, because Excel locks a file it has open against that.
                with open(csv_file, 'r+', newline='', encoding='utf-8-sig', errors='replace') as csvfile:
                    header = next(csv.reader(csvfile), [])
            except OSError as e:
                return f"Cannot write to '{csv_file}' ({e.strerror}). Close it if it is open in Excel."
            if header != headers.get(csv_file, header):
                return (f"'{csv_file}' has different columns than this version writes. "
                        "Move or rename it so a new one can be started.")
        return None

    def get_play_result(self, index, output_widget):
        # returns the play result from the cached cleaned game log
        if self.cleaned_game_log is None:
            self.get_clean_game_result(output_widget)
        try:
            play_result = self.cleaned_game_log.loc[index, 0]
            play_result = play_result.split('OFFENSE')[0] # taking only the play result from the converted panda substring
            if 'Play-Action' in play_result:
                play_result = play_result.replace('Play-Action. ', '')
            return play_result
        except KeyError:
            logger.warning("Index %s is out of bounds for the cleaned game log.", index)
            return None

    def is_accepted_penalty_play(self, play_result):
        play_text = str(play_result)
        if 'PENALTY' not in play_text.upper():
            return False
        return 'declined' not in play_text.lower()

    def get_player_performance_from_play(self, index, team_name, output_widget):
        # gets the player's performance and actions from the play +, -, etc...
        play_result = self.get_play_result(index, output_widget)
        if play_result is None:
            output_widget.append(f"Skipping play at index {index} due to missing play result.")
            return None

        player_name = self.get_player_name_from_play(play_result)
        is_offense = self.ts.check_if_in_roster(player_name, team_name)
        output_widget.append(str(play_result))

        # A play wiped out by an accepted penalty did not count, so none of its
        # receiver, coverage or pass rush results are recorded.
        accepted_penalty = self.is_accepted_penalty_play(play_result)

        if is_offense:
            return self._record_offensive_play(index, play_result, accepted_penalty, output_widget)
        return self._record_defensive_play(index, play_result, accepted_penalty, output_widget)

    def _record_offensive_play(self, index, play_result, accepted_penalty, output_widget):
        offensive_play_personnel = self.get_offensive_play_personnel(index)
        output_widget.append(f"Offensive play personnel at index {index}:")
        if offensive_play_personnel is None or offensive_play_personnel.shape[0] == 0:
            output_widget.append(f"No offensive play personnel found at index {index}")
            return None
        offensive_formation = str(offensive_play_personnel.iloc[0, 1]).strip()
        output_widget.append('Formation : ' + offensive_formation)
        offensive_play_personnel = offensive_play_personnel.drop(index=0)
        if accepted_penalty:
            output_widget.append("Skipping receiver tracking due to accepted penalty on the play.")
        elif 'pass' in play_result:
            receivers_in_play = self.get_receivers_from_play(
                play_result, offensive_play_personnel, offensive_formation, output_widget)
            output_widget.append(str(receivers_in_play))
        return offensive_play_personnel

    def _record_defensive_play(self, index, play_result, accepted_penalty, output_widget):
        defensive_play_personnel = self.get_defensive_play_personnel(index)
        offensive_play_personnel = self.get_offensive_play_personnel(index)
        offensive_formation = ''
        if offensive_play_personnel is not None and offensive_play_personnel.shape[0] > 0:
            offensive_formation = str(offensive_play_personnel.iloc[0, 1]).strip()
        output_widget.append(f"Defensive play personnel at index {index}:")
        if defensive_play_personnel is None or defensive_play_personnel.shape[0] == 0:
            output_widget.append(f"No defensive play personnel found at index {index}")
            return None

        formation = str(defensive_play_personnel.iloc[0, 1])
        output_widget.append('Formation : ' + formation)
        defensive_play_personnel = defensive_play_personnel.drop(index=0)
        normalized_defensive_personnel = self.normalize_defensive_play_personnel(defensive_play_personnel)
        if any(phrase in play_result for phrase in PASS_RUSH_PHRASES):
            if accepted_penalty:
                output_widget.append("Skipping pass rush success tracking due to accepted penalty on the play.")
            else:
                self.write_pass_rush_success_rate(
                    normalized_defensive_personnel, formation, offensive_formation, play_result,
                    output_widget, play_index=index)
        if accepted_penalty:
            output_widget.append("Skipping pass coverage tracking due to accepted penalty on the play.")
        elif any(phrase in play_result for phrase in COVERAGE_PHRASES):
            if offensive_play_personnel is None or offensive_play_personnel.empty:
                output_widget.append(
                    f"Skipping pass coverage tracking: no offensive play personnel at index {index}.")
            else:
                pass_defenders_in_play = self.get_pass_defenders_from_play(
                    formation, play_result, normalized_defensive_personnel, output_widget, offensive_play_personnel)
                output_widget.append(str(pass_defenders_in_play))
        return defensive_play_personnel

    def _append_csv(self, csv_file, header, rows, output_widget, description):
        # Append rows to a report CSV, writing the header when the file is new.
        file_exists = os.path.isfile(csv_file)
        try:
            with open(csv_file, 'a', newline='', encoding=CSV_ENCODING) as csvfile:
                writer = csv.writer(csvfile)
                if not file_exists:
                    writer.writerow(header)
                writer.writerows(rows)
            output_widget.append(f"{description} for this play appended to '{csv_file}'.")
        except OSError as e:
            output_widget.append(f"Error writing to CSV file '{csv_file}': {e}")

    def get_receivers_from_play(self, play_result, offensive_play_personnel, offensive_formation, output_widget):
        play_result = strip_penalty(play_result)
        intended_receiver_last_name = parse_intended_receiver(play_result)
        if intended_receiver_last_name is None:
            output_widget.append(f"Unrecognized pass outcome, receivers not recorded: {play_result}")
            return []
        passer = PASSER.search(play_result).group(1)
        rows = []
        for receiver in receivers_in_play(offensive_play_personnel):
            targeted = caught = rec_yards = yards_after_catch = 0
            if receiver.name.endswith(intended_receiver_last_name):
                targeted = 1
                if 'completed' in play_result:
                    caught = 1
                    rec_yards, yards_after_catch = parse_completion(play_result)
            rows.append([receiver.name, receiver.position, receiver.priority, receiver.route,
                         offensive_formation, targeted, caught, rec_yards, yards_after_catch, passer])
        self._append_csv(self.receivers_csv_file, RECEIVER_HEADER, rows, output_widget, "Receiver data")
        return rows

    def finalize_receiver_outputs(self, output_widget):
        """Build receiver summary once after all plays are processed."""
        if os.path.isfile(self.receivers_csv_file):
            self.write_receiver_pivot_summary(self.receivers_csv_file, output_widget)

    def finalize_defensive_outputs(self, output_widget):
        """Build the pass rush and pass defense summaries once after all plays are processed."""
        if os.path.isfile(self.pass_rush_csv_file):
            self.write_defensive_pivot_summary(self.pass_rush_csv_file, output_widget)
        if os.path.isfile(self.pass_def_csv_file):
            self.write_pass_defense_pivot_summary(self.pass_def_csv_file, output_widget)

    def _read_report(self, csv_file, what, output_widget, **read_options):
        # A report CSV as a DataFrame, or None (with a message) when missing or empty.
        if not os.path.isfile(csv_file):
            output_widget.append(f"Cannot create {what}. Missing '{csv_file}'.")
            return None
        df = pd.read_csv(csv_file, **read_options)
        if df.empty:
            output_widget.append(f"Cannot create {what}. {os.path.basename(csv_file)} is empty.")
            return None
        return df

    def write_receiver_pivot_summary(self, receivers_csv_file, output_widget):
        """Writes a second spreadsheet with pivot-style receiver efficiency summaries."""
        summary_csv_file = output_path('receivers_pivot_summary.csv')
        try:
            receivers_df = self._read_report(receivers_csv_file, "pivot summary", output_widget)
            if receivers_df is None:
                return
            for column in ('Yards', 'Caught?', 'Targeted?'):
                receivers_df[column] = pd.to_numeric(receivers_df[column], errors='coerce').fillna(0)

            # Pivot 1: yards per reception by receiver.
            ypr_pivot = pd.pivot_table(receivers_df, index=['Player Name'], values=['Yards', 'Caught?'],
                                       aggfunc='sum', fill_value=0).reset_index()
            ypr_pivot['Yards/Reception'] = ratio_column(ypr_pivot, 'Yards', 'Caught?', 2)
            ypr_pivot = ypr_pivot[['Player Name', 'Yards', 'Caught?', 'Yards/Reception']].rename(columns={
                'Yards': 'Total Receiving Yards',
                'Caught?': 'Total Receptions',
                'Yards/Reception': 'Yards Per Reception'
            })

            # Pivot 2: yards per route run by receiver.
            yprr_pivot = pd.pivot_table(receivers_df, index=['Player Name'], values=['Yards', 'Route'],
                                        aggfunc={'Yards': 'sum', 'Route': 'count'}, fill_value=0).reset_index()
            yprr_pivot = yprr_pivot.rename(columns={'Route': 'Total Routes Run', 'Yards': 'Total Receiving Yards'})
            yprr_pivot['Yards Per Route Run'] = ratio_column(
                yprr_pivot, 'Total Receiving Yards', 'Total Routes Run', 2)
            yprr_pivot = yprr_pivot[['Player Name', 'Total Receiving Yards', 'Total Routes Run', 'Yards Per Route Run']]

            # Pivot 3: yards by offensive formation.
            formation_pivot = pd.pivot_table(receivers_df, index=['Offensive Formation'],
                                             values=['Yards', 'Targeted?'], aggfunc='sum', fill_value=0).reset_index()
            formation_pivot = formation_pivot[['Offensive Formation', 'Yards', 'Targeted?']].rename(columns={
                'Yards': 'Total Receiving Yards',
                'Targeted?': 'Total Targets'
            })
            formation_pivot['Yards Per Target'] = ratio_column(
                formation_pivot, 'Total Receiving Yards', 'Total Targets', 2)

            write_tables(summary_csv_file, [
                ('Pivot Table - Yards Per Reception', ypr_pivot),
                ('Pivot Table - Yards Per Route Run', yprr_pivot),
                ('Pivot Table - Yards Per Formation', formation_pivot),
            ])
            output_widget.append(
                f"Receiver pivot summary updated in '{summary_csv_file}' "
                "(Yards Per Reception, Yards Per Route Run and Yards Per Formation)."
            )
        except (OSError, ValueError, KeyError, TypeError) as e:
            # OSError: reading or writing the CSV. ValueError covers pandas' ParserError and
            # EmptyDataError. KeyError: an expected column is missing from the report.
            output_widget.append(f"Error creating receiver pivot summary '{summary_csv_file}': {e}")

    def write_defensive_pivot_summary(self, pass_rush_csv_file, output_widget):
        """Writes defensive pivot-style pass-rush success summaries."""
        summary_csv_file = output_path('defensive_pass_rush_pivot_summary.csv')
        try:
            pass_rush_df = self._read_report(pass_rush_csv_file, "defensive pivot summary", output_widget)
            if pass_rush_df is None:
                return
            for column in ('Pass Rush Success', 'Blitz Occurred'):
                pass_rush_df[column] = pd.to_numeric(pass_rush_df[column], errors='coerce').fillna(0)
            if 'Play Index' in pass_rush_df.columns:
                pass_rush_df['Play Index'] = pd.to_numeric(pass_rush_df['Play Index'], errors='coerce')

            # Build a stable per-play key. Older files may not include Play Index.
            if 'Play Index' in pass_rush_df.columns and pass_rush_df['Play Index'].notna().any():
                pass_rush_df['_PlayKey'] = pass_rush_df['Play Index'].fillna(
                    pd.Series(pass_rush_df.index, index=pass_rush_df.index)
                )
            else:
                pass_rush_df['_PlayKey'] = pass_rush_df.index

            # Play Index restarts in every run and runs are appended in order, so a drop marks
            # the next run. shortcut: a run stopped early is joined to the next one if that one
            # starts at a higher index; a Run column would fix it but changes the file's columns.
            run = (pass_rush_df['_PlayKey'].diff() < 0).cumsum()
            pass_rush_df['_PlayKey'] = run.astype(str) + '-' + pass_rush_df['_PlayKey'].astype(str)

            # Pivot 1: pass rush success rate by coverage shell/formation, one row per play.
            coverage_plays_df = pass_rush_df.groupby(
                ['_PlayKey', 'Formation/Coverage'], as_index=False).agg({'Pass Rush Success': 'max'})
            coverage_pivot = success_rate_table(coverage_plays_df, 'Formation/Coverage', 'Pass Rush Success', (
                'Formation/Coverage', 'Total Pass Rush Successes', 'Number of Times Called',
                'Pass Rush Success Rate'))

            # Pivot 2: pass rush success rate by whether a blitz occurred, one row per play.
            pass_rush_plays_df = pass_rush_df.groupby('_PlayKey', as_index=False).agg({
                'Blitz Occurred': 'max',
                'Pass Rush Success': 'max'
            })
            blitz_pivot = success_rate_table(pass_rush_plays_df, 'Blitz Occurred', 'Pass Rush Success', (
                'Blitz Occurred', 'Total Successful Pass Rush Plays', 'Total Plays', 'Pass Rush Success Rate'))
            blitz_pivot['Blitz Occurred'] = blitz_pivot['Blitz Occurred'].apply(
                lambda value: 'Yes' if int(value) == 1 else 'No')

            # Pivot 3: each rusher's pass rush success rate per rushing pass play.
            player_plays_df = pass_rush_df.groupby(
                ['_PlayKey', 'Defender Name'], as_index=False).agg({'Pass Rush Success': 'max'})
            player_pivot = success_rate_table(player_plays_df, 'Defender Name', 'Pass Rush Success', (
                'Defender Name', 'Total Pass Rush Successes', 'Number of Pass Plays Rushing',
                'Pass Rush Success Rate'))

            write_tables(summary_csv_file, [
                ('Pivot Table - Pass Rush Success Rate Per Coverage', coverage_pivot),
                ('Pivot Table - Pass Rush Success Rate Per Play With Blitz', blitz_pivot),
                ('Pivot Table - Player Pass Rush Success Rate Per Rush', player_pivot),
            ])
            output_widget.append(
                f"Defensive pivot summary updated in '{summary_csv_file}' (coverage, blitz, and player pass-rush rates)."
            )
        except (OSError, ValueError, KeyError, TypeError) as e:
            # Same failure modes as the receiver summary: CSV I/O, pandas parse errors, missing columns.
            output_widget.append(f"Error creating defensive pivot summary '{summary_csv_file}': {e}")

    def write_pass_defense_pivot_summary(self, pass_def_csv_file, output_widget):
        """Writes pass defense summaries: targets, completions and yards allowed per
        primary defender and per coverage call."""
        summary_csv_file = output_path('pass_def_pivot_summary.csv')
        try:
            pass_def_df = self._read_report(pass_def_csv_file, "pass defense pivot summary", output_widget,
                                            keep_default_na=False)
            if pass_def_df is None:
                return
            for column in ('Caught?', 'Yards'):
                pass_def_df[column] = pd.to_numeric(pass_def_df[column], errors='coerce').fillna(0)
            pass_def_df['Coverage Call'] = pass_def_df['Formation'].map(coverage_call)

            def allowed_table(df, index, index_label):
                table = df.groupby(index, as_index=False).agg(
                    Targets=('Caught?', 'count'),
                    Completions_Allowed=('Caught?', 'sum'),
                    Yards_Allowed=('Yards', 'sum'),
                ).rename(columns={index: index_label, 'Completions_Allowed': 'Completions Allowed',
                                  'Yards_Allowed': 'Yards Allowed'})
                table['Completion Rate Allowed'] = ratio_column(table, 'Completions Allowed', 'Targets', 3)
                table['Yards Per Target'] = ratio_column(table, 'Yards Allowed', 'Targets', 2)
                return table

            credited = pass_def_df[pass_def_df['Player Name'] != '']
            write_tables(summary_csv_file, [
                ('Pivot Table - Pass Defense Per Defender', allowed_table(credited, 'Player Name', 'Defender Name')),
                ('Pivot Table - Pass Defense Per Coverage', allowed_table(pass_def_df, 'Coverage Call', 'Coverage')),
            ])
            output_widget.append(
                f"Pass defense pivot summary updated in '{summary_csv_file}' (per defender and per coverage).")
        except (OSError, ValueError, KeyError, TypeError) as e:
            # Same failure modes as the receiver summary: CSV I/O, pandas parse errors, missing columns.
            output_widget.append(f"Error creating pass defense pivot summary '{summary_csv_file}': {e}")

    def get_coverage_assignment(self, route, position, off_formation, def_formation):
        # Dispatcher for coverage assignment classes. FOF8 can add a modifier after the
        # coverage ("Cover-1, Buzz"); the coverage name is matched anywhere in the call.
        if 'Man to Man' in def_formation:
            return ManCoverageAssignment(route, position, off_formation, def_formation)
        elif 'Tampa-2' in def_formation:
            return Tampa2CoverageAssignment(route, position, off_formation, def_formation)
        elif 'Cover-1' in def_formation:
            return Cover1Assignment(route, position, off_formation, def_formation)
        elif 'Cover-2' in def_formation:
            return Cover2Assignment(route, position, off_formation, def_formation)
        elif 'Cover-3 Sky' in def_formation:
            return Cover3SkyAssignment(route, position, off_formation, def_formation)
        elif 'Cover-3 Cloud' in def_formation:
            return Cover3CloudAssignment(route, position, off_formation, def_formation)
        elif 'Cover-4' in def_formation:
            return Cover4Assignment(route, position, off_formation, def_formation)
        elif 'Press-1' in def_formation:
            return Press1Assignment(route, position, off_formation, def_formation)
        elif 'Press-2' in def_formation:
            return Press2Assignment(route, position, off_formation, def_formation)
        else:
            return None

    def normalize_defensive_play_personnel(self, defensive_play_personnel):
        # Already normalized (the play loop normalizes once and passes it on): leave as is.
        if tuple(defensive_play_personnel.columns) == self.NORMALIZED_DEFENSE_COLUMNS:
            return defensive_play_personnel
        defensive_play_personnel = defensive_play_personnel.copy()
        defensive_play_personnel.columns = ['Position_Player', 'Assignment', 'Rating']
        defensive_play_personnel[['Position', 'Player']] = defensive_play_personnel['Position_Player'].str.split(' ', n=1, expand=True)
        defensive_play_personnel = defensive_play_personnel.drop(columns=['Position_Player'])
        defensive_play_personnel = defensive_play_personnel[list(self.NORMALIZED_DEFENSE_COLUMNS)]
        for column in ('Position', 'Player', 'Assignment'):
            defensive_play_personnel[column] = defensive_play_personnel[column].astype(str).str.strip()
        return defensive_play_personnel

    def get_pass_rushers_from_play(self, play_result):
        # The defenders credited with the pressure, as a list of names (empty if none).
        # A sack can be shared: "sacked by OLB Sherman Lucier and DE Otis Ashcraft".
        name_token = r"[A-Z][A-Za-z'.\-]*"
        full_name = rf"({name_token}\s+{name_token})"
        position = r"(?:[A-Z]{1,5}\s+)?"
        patterns = [
            # Example: "... sacked by OLB Martin Prescott ..." (optionally "and DE Otis Ashcraft")
            rf"\bsacked\s+by\s+{position}{full_name}(?:\s+and\s+{position}{full_name})?\b",
            # Example: "DE Freddie Weaver hurried the quarterback ..."
            rf"\b{position}{full_name}\s+hurried\b",
            # Fallback for formats without position token.
            rf"\b{full_name}\s+(?:sacked|hurried)\b",
        ]
        for pattern in patterns:
            match = re.search(pattern, play_result)
            if match:
                return [name.strip() for name in match.groups() if name]
        return []

    def defender_name_matches_pass_rusher(self, defender_name, pass_rusher_name):
        if not defender_name or not pass_rusher_name:
            return False

        def normalize_for_match(name):
            # Keep only letters and spaces so A.J. Rubble, A Rubble, and A.Rubble align.
            cleaned = re.sub(r"[^A-Za-z\s]", " ", str(name))
            tokens = [token for token in cleaned.split() if token]
            if not tokens:
                return '', ''
            return tokens[0][0].upper(), tokens[-1].upper()

        defender_initial, defender_last = normalize_for_match(defender_name)
        rusher_initial, rusher_last = normalize_for_match(pass_rusher_name)

        return (
            defender_last != '' and
            defender_last == rusher_last and
            defender_initial != '' and
            defender_initial == rusher_initial
        )

    def write_pass_rush_success_rate(self, defensive_play_personnel, def_formation, off_formation, play_result, output_widget, play_index=None):
        # The caller skips plays wiped out by an accepted penalty.
        pass_rusher_names = self.get_pass_rushers_from_play(play_result)
        blitz_occurred = int((defensive_play_personnel['Assignment'] == 'Blitz Passer').any())
        pass_rush_rows = []

        for _, defender_row in defensive_play_personnel.iterrows():
            assignment = str(defender_row['Assignment']).strip()
            if assignment not in ('Rush Passer', 'Blitz Passer'):
                continue
            defender_name = str(defender_row['Player']).strip()
            pass_rush_success = int(any(self.defender_name_matches_pass_rusher(defender_name, rusher)
                                        for rusher in pass_rusher_names))
            pass_rush_rows.append([
                play_index,
                defender_name,
                str(defender_row['Position']).strip(),
                assignment,
                str(def_formation).strip(),
                str(off_formation).strip(),
                int(assignment == 'Blitz Passer'),
                blitz_occurred,
                pass_rush_success
            ])

        if pass_rush_rows:
            self._append_csv(self.pass_rush_csv_file, PASS_RUSH_HEADER, pass_rush_rows, output_widget,
                             "Pass rush success data")

    def _defender_at(self, defense, position):
        # (position, name, assignment) of the defender the play table lists at a
        # position, or None when nobody played there.
        row = defense[defense['Position'] == position]
        if row.empty:
            return None
        return position, str(row['Player'].iloc[0]), str(row['Assignment'].iloc[0])

    def _explicit_double(self, defense, receiver_position):
        # A defender the play table assigns to double this receiver, by the table's own position
        # name: "Double X(SE)", "Double SLOT", "Double TE".
        label = f"Double {receiver_position}"
        row = defense[defense['Assignment'] == label]
        if row.empty:
            row = defense[defense['Assignment'].str.contains(label, case=False, regex=False)]
        if row.empty:
            return None
        # Recorded as a double team on the receiver, whichever receiver it is.
        return str(row['Position'].iloc[0]), str(row['Player'].iloc[0]), 'Double Coverage Receiver'

    def _credit_coverage(self, coverage, receiver, defense, formation, output_widget, play_result=''):
        """The (position, name, coverage type) of the primary defender and the double on
        this receiver. The coverage call says who should cover him; the play table says
        what each defender actually did, and that decides who gets the credit."""
        route = receiver.route
        prim_position, doub_position = coverage.assign() if coverage else (None, None)
        double = (doub_position, '', '')

        # With two tight ends or slots the label fits both, but the play text says when the
        # targeted receiver is not the one who was doubled.
        explicit_double = None
        if 'away from the double coverage' not in play_result:
            explicit_double = self._explicit_double(defense, receiver.position)
        if explicit_double is not None:
            double = explicit_double
            output_widget.append(
                f"Explicit double coverage found: {double[2]} by {double[0]} {double[1]}")

        if prim_position is None:
            target = f"{receiver.coverage_position} {receiver.name} ({receiver.route})"
            if coverage is None:
                output_widget.append(f"No coverage rules for the call '{formation}', so no defender "
                                     f"is credited for {target}.")
            else:
                output_widget.append(f"The coverage rules assign no defender to {target} "
                                     f"against '{formation}'.")
            return (None, '', ''), double

        primary = self._defender_at(defense, prim_position)
        if primary is None:
            output_widget.append(f"No defender found for assigned position {prim_position}")
            primary = (prim_position, '', '')
        if doub_position is not None and explicit_double is None:
            double = self._defender_at(defense, doub_position) or double

        if double[1] and double[1] == primary[1]:
            double = NO_DEFENDER

        # A defender who rushed, blitzed or spied the QB was not covering, so he gets no credit.
        if double[2] and not is_pass_coverage(double[2]):
            double = NO_DEFENDER
        if primary[2] and not is_pass_coverage(primary[2]):
            if double[0]:
                primary, double = double, NO_DEFENDER
            else:
                # Nobody else had him: record why the receiver was left uncovered.
                primary = ('', '', uncovered(primary[0], primary[2]))
                output_widget.append(f"{receiver.coverage_position} {receiver.name} was left uncovered: "
                                     f"{primary[2]}.")
        double = (double[0] or '', double[1], double[2])

        primary, double = promote_deep_zone_on_deep_route(route, primary, double)

        # Still a short zone defender on a deep route with nobody deep over him: the
        # coverage named a defender FOF moved underneath on this play. Credit whoever the
        # play table shows in the deep zone instead.
        if route in DEEP_ROUTES and primary[2] == 'Short Zone' and not double[0] and coverage:
            primary = find_deep_zone_defender(defense, coverage.deep_zone_candidates()) or primary

        # The mirror case: a deep zone defender credited on a short route. Hand the
        # receiver to the short zone defender who had him instead.
        deep_zone_underneath = getattr(coverage, 'DEEP_ZONE_UNDERNEATH', frozenset())
        primary, double = promote_short_zone_on_short_route(route, primary, double, deep_zone_underneath)
        if (route in CoverageAssignments.SHORT_ROUTES and primary[2] == 'Deep Zone'
                and primary[0] not in deep_zone_underneath and not double[0] and coverage):
            primary = find_short_zone_defender(defense, coverage.short_zone_candidates()) or primary
        return primary, double

    def get_pass_defenders_from_play(self, formation, play_result, defensive_play_personnel, output_widget, offensive_play_personnel):
        """Credit the targeted receiver's defenders, append the play to pass_def_in_game.csv
        and return a list with a dict for the credited primary defender (empty if none)."""
        play_result = strip_penalty(play_result)
        off_formation = str(offensive_play_personnel.iloc[0, 1])
        defense = self.normalize_defensive_play_personnel(defensive_play_personnel)

        intended_receiver_last_name = parse_intended_receiver(play_result)
        if intended_receiver_last_name is None:
            output_widget.append(f"Unrecognized pass outcome, coverage not recorded: {play_result}")
            return []
        receiver = next((r for r in receivers_in_play(offensive_play_personnel.iloc[1:])
                         if r.name.endswith(intended_receiver_last_name)), None)
        if receiver is None:
            return []

        coverage = self.get_coverage_assignment(receiver.route, receiver.coverage_position, off_formation, formation)
        primary, double = self._credit_coverage(
            coverage, receiver, defense, formation, output_widget, play_result)

        pass_defenders = []
        if primary[1]:
            pass_defenders.append({
                "assigned_position": primary[0],
                "defender_name": primary[1],
                "coverage_type": primary[2],
                "receiver_position": receiver.coverage_position,
                "route": receiver.route,
                "def_formation": formation,
                "off_formation": off_formation
            })
            output_widget.append(
                f"Primary defender: {primary[1]} ({primary[0]}), Coverage: {primary[2]}, "
                f"Receiver: {receiver.coverage_position}, Route: {receiver.route}, "
                f"Def: {formation}, Off: {off_formation}"
            )

        caught = rec_yards = yards_after_catch = 0
        if 'completed' in play_result:
            caught = 1
            rec_yards, yards_after_catch = parse_completion(play_result)

        row = [primary[1], primary[0], receiver.coverage_position, receiver.route, primary[2], formation,
               caught, rec_yards, yards_after_catch, double[0], double[1], double[2]]
        self._append_csv(self.pass_def_csv_file, PASS_DEF_HEADER, [row], output_widget, "Pass defender data")
        return pass_defenders
