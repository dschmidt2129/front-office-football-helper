# Front Office Football 8 Helper

A comprehensive PyQt5-based analysis tool that parses and processes game logs from **Front Office Football 8** (FOF8), providing detailed insights into offensive and defensive play personnel, formations, route assignments, and coverage schemes.

## Overview

This application automates the analysis of FOF8 game simulations by:
- Extracting and cleaning play data from game logs
- Identifying offensive and defensive personnel for each play
- Analyzing receiver routes and targeting information
- Determining defensive coverage assignments based on formations and routes
- Generating CSV reports for further analysis

## Key Features

### 1. **Game Log Processing**
- Parses HTML-formatted game logs from FOF8 installations
- Cleans and filters unwanted plays (penalties, kickoffs, punts, etc.)
- Caches game data for efficient repeated access
- Processes on a background thread and streams progress to the window, which stays responsive

### 2. **Play Analysis**
- Extracts player names and actions from play descriptions
- Identifies offensive and defensive formations
- Tracks receiver routes (14 route types)
- Records targeting, completion, and yardage statistics
- Calculates yards after catch (YAC)

### 3. **Coverage Assignment Intelligence**
Implements multiple defensive coverage schemes:
- **Man Coverage** - Man-to-man defensive assignments
- **Tampa 2** - Two-deep coverage with middle linebacker robber
- **Cover 1** - One-safety coverage with man underneath
- **Cover 2** - Two-safety coverage with cornerback zones
- **Cover 3** - Sky and Cloud variants of three-deep coverage
- **Cover 4** - Four-deep coverage scheme
- **Press** - Press-man coverage variants (Press 1, Press 2)

Coverage logic accounts for:
- Offensive receiver positions (X, Y, Z, R, S, U, V, T, RB, FB)
- Receiver route types and depths
- Offensive formation codes
- Defensive formation types (Regular, Nickel, Dime, 4-3, 3-4)
- Double-team assignments

FOF8 can add a modifier after the coverage call, as in `43 Under, Regular Personnel, Cover-1, Buzz`. The coverage named before the modifier (here Cover-1) decides the assignments. The exceptions are `Cover-1, Buzz` and `Press-1, Buzz`, where the MLB is also the double coverage defender on a Dig, Slant or Curl when the play table shows him in a short zone.

### 4. **Data Integration**
Leverages FOF8 league data files:
- **player_information.csv** - Player roster and biographical data
- **player_record.csv** - Player team assignments and history
- **team_information.csv** - Team identification and metadata
- **standings.csv** - Each team's division, used to tell apart the two New York teams and the two Los Angeles teams
- **lastboxlog.html** - Complete game play-by-play records

## Application Architecture

### Core Services

#### **GameService** (`game_service.py`)
Orchestrates game log parsing and play analysis:
- Reads and caches HTML game log tables
- Cleans play data by filtering irrelevant plays
- Extracts play descriptions and personnel
- Identifies receivers and pass defenders
- Manages offensive and defensive personnel for each play

#### **PlayerService** (`player_service.py`)
Loads the player data:
- Reads `player_information.csv` (names) and `player_record.csv` (each player's team) once and caches them
- `TeamService` uses both to check which team a player is on

#### **TeamService** (`team_service.py`)
Handles team-related queries:
- Maps team names to team IDs. `team_information.csv` gives only the city, so "New York (Giants)" and "New York (Jets)" (and the two Los Angeles teams) are told apart by conference: the Giants and Rams play in the NC, the Jets and Chargers in the AC, and `standings.csv` says which conference each team id is in
- Verifies player roster membership
- Shares its `PlayerService`, so the player CSVs are read once

#### **FrontOfficeFootballService** (`front_office_football_service.py`)
High-level orchestration service:
- Coordinates play-by-play processing
- Integrates game service operations
- Manages sequential play analysis workflow
- Handles errors gracefully with logging

#### **CoverageAssignments** (`coverage_assignments.py`)
Defensive coverage assignment engine:
- Base `CoverageAssignments` abstract class
- 9 coverage scheme implementations (Man, Tampa 2, Cover 1-4, Press variants)
- Position-specific and formation-aware routing logic
- Returns primary and double-team defender assignments

### User Interface

#### **FOF8FolderSelector** (`main.py`)
- Folder path selection widget
- Default path suggestion (FOF8 standard installation location)
- Browse dialog for custom installations
- Path validation and display

#### **Home** (Main Window)
- Two-column layout (controls and output)
- Team selector dropdown (32 NFL teams)
- Process Game Files button
- Clear Game Log button
- Real-time output logging text box
- Integrated folder selector component

#### **ProcessingWorker** (`main.py`)
- Runs the processing on a background thread, so the window stays responsive
- Sends each progress message to the output box as a Qt signal
- Closing the window mid-run stops processing after the current play and waits for it to finish

## Supported Features

### Receiver Route Types
Routes are grouped by depth, as FOF8 names them:
- **Short Routes**: Screen, Flat (0-4), Dig (0-4), Out (5-8), Slant (5-8), Comeback (9-12), Curl (9-12)
- **Deep Inside Routes**: Deep In (13-18), Post (19-26)
- **Deep Outside Routes**: Deep Out (13-18), Corner (19-26), Fade (27-39), Deep Fade (40+), and the Wheel (9-18), which is covered by the deep defender on the receiver's side

### Offensive Formations
The play table gives the offensive formation as a personnel group and a formation, for example `113 Personnel, Weak formation`:
- The personnel group counts the backs, tight ends and wide receivers on the field (`113` is 1 RB, 1 TE, 3 WR)
- The formation names the alignment, including which side is strong or weak

### Defensive Formations
Tracked formation types:
- Regular packages
- Nickel (5-DB) packages
- Dime (6-DB) packages
- 4-3 and 3-4 front variations

### Defensive Positions
Comprehensive position tracking:
- Cornerbacks (LCB, RCB)
- Safeties (FS, SS)
- Linebackers (MLB, SILB, WILB, SLB, WLB)
- Nickelback (NB)
- Dime back (DB)

## Data Output

### CSV Report: `receivers_in_game.csv`
Generated file containing receiver-level statistics:
- Player Name
- Position, as the play table lists it (X(SE), Z(FL), SLOT, TE, RB, FB)
- Route Priority (Primary, Secondary, Outlet)
- Route Type
- Offensive Formation
- Targeted? (Boolean)
- Caught? (Boolean)
- Receiving Yards
- Yards After Catch (YAC)
- Passer Name

### CSV Report: `receivers_pivot_summary.csv`
Generated summary file containing three pivot-style receiver efficiency tables:

1. Pivot Table - Yards Per Reception
- Grouped by Player Name
- Columns: Total Receiving Yards, Total Receptions, Yards Per Reception

2. Pivot Table - Yards Per Route Run
- Grouped by Player Name
- Columns: Total Receiving Yards, Total Routes Run, Yards Per Route Run

3. Pivot Table - Yards Per Formation
- Grouped by Offensive Formation
- Columns: Total Receiving Yards, Total Targets, Yards Per Target

### CSV Report: `pass_rush_success_rate.csv`
Generated file containing pass-rush attempt level defensive data (one row per defender rushing on a qualifying pass play):
- Play Index
- Defender Name
- Defender Position
- Defense Coverage (assignment label, for example `Rush Passer` or `Blitz Passer`)
- Formation/Coverage (defensive shell used on the play)
- Offensive Formation
- Blitz (1 if this defender blitzed, else 0)
- Blitz Occurred (1 if any defender blitzed on the play, else 0)
- Pass Rush Success (1 if this defender is credited with the sack or hurry, else 0; on a shared sack both defenders get 1)

Pass-rush rows are not written for a play that an accepted penalty cancels.
A penalty cancels the play unless it was declined or is Unsportsmanlike Conduct, Unnecessary Roughness or Intentional Face Mask, which do not cancel the play.

### CSV Report: `defensive_pass_rush_pivot_summary.csv`
Generated summary file containing three pivot-style defensive efficiency tables:

1. Pivot Table - Pass Rush Success Rate Per Coverage
- Grouped by Formation/Coverage
- Columns: Total Pass Rush Successes, Number of Times Called, Pass Rush Success Rate

2. Pivot Table - Pass Rush Success Rate Per Play With Blitz
- Grouped by Blitz Occurred (`Yes`/`No`)
- Columns: Total Successful Pass Rush Plays, Total Plays, Pass Rush Success Rate

3. Pivot Table - Player Pass Rush Success Rate Per Rush
- Grouped by Defender Name
- Columns: Total Pass Rush Successes, Number of Pass Plays Rushing, Pass Rush Success Rate

### CSV Report: `pass_def_in_game.csv`
Generated file with one row per pass the selected team defended (completions, incompletions, interceptions and passes blocked at the line; dropped passes are not included):
- Player Name and Position - the primary defender credited with the coverage (empty if no defender could be credited)
- Receiver - the targeted receiver's position code in the coverage rules (X(SE), Z(FL), R/S/V for the 1st/2nd/3rd slot, Y/T/U for the 1st/2nd/3rd tight end, RB, FB)
- Route
- Coverage - what the play table shows the primary defender doing (for example `Short Zone`, `Deep Zone`, `Man-to-Man`). When the defender the coverage call names was rushing, blitzing, spying the quarterback or doubling another receiver and nobody else had the receiver, it says so, for example `Uncovered (LCB blitzed)` or `Uncovered (NB Double X(SE))`, and no defender is credited. `Double Coverage Receiver` with no primary defender means only the double coverage defender had him. A row with no defender and an empty Coverage column means the coverage rules have no assignment for that receiver
- Formation - the full defensive call
- Caught? (1 or 0), Yards, YAC
- DC Position, DC Player Name, DC Coverage - the double coverage defender, if any

The coverage call says who should cover the receiver; the play table says what each defender actually did, and that decides who is credited. A defender who rushed, blitzed or spied the quarterback is never credited. A defender the play table shows on a double (`Double X(SE)`) is only recorded as the double coverage defender, and only on the receiver he doubled. See [COVERAGE_ASSIGNMENTS.md](COVERAGE_ASSIGNMENTS.md) for the rules.

### CSV Report: `pass_def_pivot_summary.csv`
Generated summary file containing two pass defense tables:

1. Pivot Table - Pass Defense Per Defender
- Grouped by the credited primary defender
- Columns: Targets, Completions Allowed, Yards Allowed, Completion Rate Allowed, Yards Per Target

2. Pivot Table - Pass Defense Per Coverage
- Grouped by the coverage call (for example `Cover-2` or `Cover-1, Buzz`)
- Same columns

### Report files across runs
The per-play CSVs (`receivers_in_game.csv`, `pass_rush_success_rate.csv`, `pass_def_in_game.csv`) are appended to on every run and the summaries are rebuilt from everything in them. `Play Index` restarts in every run; the pass rush summary counts each run's plays separately by their order in the file, so do not sort it. Processing the same game twice counts it twice; delete the CSVs to start fresh.

## Installation & Setup

### Requirements
- Python 3.10 or later
- Front Office Football 8 installation
- The packages in `requirements.txt` (PyQt5, pandas, lxml)

```bash
pip install -r requirements.txt
```

To run the tests, also install the development packages:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

`tests/coverage_rules.csv` holds the expected answer of every coverage rule. After changing a rule on purpose, run `python tests/test_coverage_rules.py` to rewrite it, and check in its diff that only the rules you meant to change did.

### Configuration
The league to read is set by `LEAGUE_ID` in `settings.py`:
- Default league ID: `SFL00004`
- Paths: `leaguedata/SFL00004/` and `leagues/SFL00004/`

## Usage

1. Launch the application:
   ```bash
   python main.py
   ```

2. Select or browse to your FOF8 installation folder

3. Choose the team to analyze from the dropdown

4. Click "Process Game Files" to begin analysis

5. Monitor progress in the output log

6. Review `receivers_in_game.csv` for detailed receiver statistics
7. Review `receivers_pivot_summary.csv` for receiver efficiency pivot tables
8. Review `pass_rush_success_rate.csv` for defender-level pass-rush attempts
9. Review `defensive_pass_rush_pivot_summary.csv` for defensive pass-rush success-rate pivot tables
10. Review `pass_def_in_game.csv` and `pass_def_pivot_summary.csv` for pass coverage results

## Technical Implementation Details

### Error Handling
- Nothing is processed or written when the selected team did not play in the last game, when a report CSV is open in Excel, or when a report CSV has different columns than this version writes; the output log says which
- A play that fails to parse is reported in the output log as `Error at play N: <error>` and skipped; the rest of the game is still processed
- A pass outcome the parser does not recognise is reported and not recorded
- A failure outside the play loop is reported as `Processing failed: <error>`, and the buttons are re-enabled

### Performance Optimizations
- Single-pass HTML table parsing and caching
- DataFrame caching for player/team lookups
- Summary files are built once, after the last play
- Real-time UI updates: processing runs on a background thread (`ProcessingWorker`) and sends each message to the window as a Qt signal, so the processing modules do not depend on Qt

### Data Filtering
Automatically removes non-standard plays:
- Kicks (field goals, extra points, kickoffs)
- Punts
- Pre-snap penalties (lines that are only a penalty, such as a false start)
- Special situations (coin tosses, time-outs, kneel-downs, spikes)
- Two-point conversion attempts
- Game start/end markers

A play cancelled by an accepted penalty stays in the log, but none of its receiver, coverage or pass rush results are recorded. A play whose penalty was declined, or was Unsportsmanlike Conduct, Unnecessary Roughness or Intentional Face Mask, is recorded normally.

## File Structure

```
front-office-football-helper/
├── main.py                           # Application entry point and UI
├── game_service.py                   # Game log parsing and play analysis
├── player_service.py                 # Player lookup and roster management
├── team_service.py                   # Team queries and roster verification
├── front_office_football_service.py  # High-level orchestration
├── coverage_assignments.py           # Defensive coverage scheme logic
├── settings.py                       # League id and report location
├── requirements.txt                  # Runtime packages
├── requirements-dev.txt              # Test and build packages
├── tests/                            # pytest suite
├── receivers_in_game.csv             # Generated report (output)
├── receivers_pivot_summary.csv       # Generated report (output)
├── pass_rush_success_rate.csv        # Generated report (output)
├── defensive_pass_rush_pivot_summary.csv # Generated report (output)
├── pass_def_in_game.csv              # Generated report (output)
├── pass_def_pivot_summary.csv        # Generated report (output)
└── build/                            # Build output directory
```

## Future Enhancement Opportunities

- Run defense personnel analysis
- Defensive coordinator scheme identification
- Statistical comparison across coverage types
- Interactive visualization of play charts
- Season-wide aggregate statistics
- Machine learning-based coverage prediction
- Export to additional formats (Excel, JSON)

## Notes

- Faulthandler is enabled for debugging assistance
- All service classes implement data caching for performance
- Processing runs on a background thread, so the window never freezes during a run
- Coverage logic accounts for 10+ formation variations per scheme
- Team roster validation prevents cross-team player name conflicts

## License

This project is created for Front Office Football 8 analysis purposes.

## Support

For issues or questions, consult the inline code documentation and error messages in the application output log.
