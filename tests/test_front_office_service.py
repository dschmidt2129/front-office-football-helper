import pytest

from front_office_football_service import FrontOfficeFootballService


class DummyGameService:
    def __init__(self, *_args, **_kwargs):
        self.calls = []

    def get_clean_game_result(self, *_args, **_kwargs):
        return ["play1", "play2", "play3"]

    def get_player_performance_from_play(self, index, *_args, **_kwargs):
        self.calls.append(index)
        if index == 1:
            raise IndexError("bad play")
        if index == 2:
            raise KeyError("missing column")
        return {"index": index}

    def team_played(self, *_args, **_kwargs):
        return True

    def report_problem(self):
        return None

    def finalize_receiver_outputs(self, *_args, **_kwargs):
        self.finalized = getattr(self, "finalized", 0) + 1

    def finalize_defensive_outputs(self, *_args, **_kwargs):
        self.defense_finalized = getattr(self, "defense_finalized", 0) + 1


def test_iterate_through_gamelog_handles_success_and_exceptions(monkeypatch, output_widget):
    monkeypatch.setattr("front_office_football_service.GameService", DummyGameService)

    service = FrontOfficeFootballService("path")
    service.iterate_through_gamelog("Cleveland", output_widget)

    assert "Processing play 0" in output_widget.messages
    assert "Error at play 1: IndexError: bad play" in output_widget.messages
    assert "Error at play 2: KeyError: 'missing column'" in output_widget.messages
    assert "Processing play 2" in output_widget.messages
    assert output_widget.messages[-1] == "Finished processing all plays."
    assert service.gs.finalized == 1
    assert service.gs.defense_finalized == 1


def test_iterate_through_gamelog_lets_unexpected_errors_propagate(monkeypatch, output_widget):
    # Only malformed-play errors are skipped; anything else is a bug and should stop the run.
    class BrokenGameService(DummyGameService):
        def get_player_performance_from_play(self, index, *_args, **_kwargs):
            raise RuntimeError("unexpected")

    monkeypatch.setattr("front_office_football_service.GameService", BrokenGameService)

    service = FrontOfficeFootballService("path")
    with pytest.raises(RuntimeError, match="unexpected"):
        service.iterate_through_gamelog("Cleveland", output_widget)


def test_iterate_through_gamelog_stops_when_asked(monkeypatch, output_widget):
    monkeypatch.setattr("front_office_football_service.GameService", DummyGameService)

    service = FrontOfficeFootballService("path")
    service.iterate_through_gamelog("Cleveland", output_widget, should_stop=lambda: len(service.gs.calls) >= 1)

    assert service.gs.calls == [0]
    assert "Stopped before play 1." in output_widget.messages
    # The summaries are still written for the plays that were processed.
    assert service.gs.finalized == 1
    assert service.gs.defense_finalized == 1
