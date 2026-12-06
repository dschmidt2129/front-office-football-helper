import sys

import main


def test_folder_selector_default_and_browse(monkeypatch, tmp_path):
    selector = main.FOF8FolderSelector()
    assert selector.get_selected_path()

    picked = str(tmp_path)
    monkeypatch.setattr(main.QFileDialog, "getExistingDirectory", lambda *args, **kwargs: picked)
    selector.browse_folder()
    assert selector.get_selected_path() == picked


def test_home_clear_log():
    home = main.Home()
    home.output_box.append("hello")
    home.clear_log_click()
    assert home.output_box.messages == []


def _patch_service(monkeypatch, iterate):
    # Replace FrontOfficeFootballService; iterate(team, output, should_stop) runs as the game.
    class DummyFOF:
        def __init__(self, path):
            self.path = path

        def iterate_through_gamelog(self, team, output, should_stop=None):
            iterate(team, output, should_stop)

    monkeypatch.setitem(sys.modules, "front_office_football_service",
                        type("mod", (), {"FrontOfficeFootballService": DummyFOF}))


def test_invalid_path_shows_message_and_starts_nothing(monkeypatch, tmp_path):
    home = main.Home()
    monkeypatch.setattr(home.folder_selector, "get_selected_path", lambda: str(tmp_path / "missing"))

    home.process_game_click()

    assert "Invalid path selected" in home.output_box.messages[0]
    assert home._worker is None
    assert home.process_game.isEnabled()
    assert home.clear_log.isEnabled()


def test_run_streams_messages_to_the_output_box(monkeypatch, tmp_path):
    home = main.Home()
    monkeypatch.setattr(home.folder_selector, "get_selected_path", lambda: str(tmp_path))
    seen = {}

    def iterate(team, output, should_stop):
        seen["team"] = team
        output.append("Processing play 0")

    _patch_service(monkeypatch, iterate)
    home.process_game_click()

    assert seen["team"] == main.TEAMS[0]
    assert home.output_box.messages == ["Processing play 0"]


def test_buttons_disabled_during_run_and_reenabled_after(monkeypatch, tmp_path):
    home = main.Home()
    monkeypatch.setattr(home.folder_selector, "get_selected_path", lambda: str(tmp_path))
    states = []
    _patch_service(monkeypatch, lambda *_args: states.append(
        (home.process_game.isEnabled(), home.clear_log.isEnabled())))

    home.process_game_click()

    assert states == [(False, False)]
    assert home.process_game.isEnabled()
    assert home.clear_log.isEnabled()
    assert home._worker is None and home._thread is None


def test_failed_run_reports_error_and_reenables_buttons(monkeypatch, tmp_path):
    home = main.Home()
    monkeypatch.setattr(home.folder_selector, "get_selected_path", lambda: str(tmp_path))

    def boom(*_args):
        raise RuntimeError("processing failed")

    _patch_service(monkeypatch, boom)
    home.process_game_click()

    assert home.output_box.messages == ["Processing failed: RuntimeError: processing failed"]
    assert home.process_game.isEnabled()
    assert home.clear_log.isEnabled()


def test_worker_stop_request_reaches_the_service():
    worker = main.ProcessingWorker("path", "Cleveland")
    assert worker.stop_requested() is False
    worker.request_stop()
    assert worker.stop_requested() is True


def test_close_during_run_requests_stop(tmp_path):
    home = main.Home()
    home._worker = main.ProcessingWorker(str(tmp_path), "Cleveland")
    home._thread = main.QThread()

    class Event:
        accepted = False

        def accept(self):
            self.accepted = True

    event = Event()
    home.closeEvent(event)

    assert home._worker.stop_requested()
    assert event.accepted
