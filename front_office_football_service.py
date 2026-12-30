from game_service import GameService


class FrontOfficeFootballService:
    def __init__(self, path):
        self.gs = GameService(path)

    def iterate_through_gamelog(self, team_city, output_widget, should_stop=None):
        """Process every play of the last game for team_city, then write the summaries.

        output_widget only needs an append(text) method. should_stop, if given, is checked
        before each play; returning True ends the run early (the summaries are still written).
        """
        # Every play not by this team counts as its defense, so a team that was not in the
        # game would be given both teams' plays.
        if not self.gs.team_played(team_city):
            output_widget.append(
                f"Nothing was processed: {team_city} did not play in the last game, or the exported "
                "player files are out of date.")
            return
        problem = self.gs.report_problem()
        if problem:
            output_widget.append(f"Nothing was processed: {problem}")
            return
        play_results = self.gs.get_clean_game_result(output_widget)
        for play_counter in range(len(play_results)):
            if should_stop is not None and should_stop():
                output_widget.append(f"Stopped before play {play_counter}.")
                break
            output_widget.append(f"Processing play {play_counter}")
            try:
                self.gs.get_player_performance_from_play(play_counter, team_city, output_widget)
            except (ValueError, IndexError, KeyError, AttributeError, TypeError) as e:
                # A malformed play (bad text or personnel table) is skipped; the rest of the game carries on.
                output_widget.append(f"Error at play {play_counter}: {type(e).__name__}: {e}")
        self.gs.finalize_receiver_outputs(output_widget)
        self.gs.finalize_defensive_outputs(output_widget)
        output_widget.append("Finished processing all plays.")
