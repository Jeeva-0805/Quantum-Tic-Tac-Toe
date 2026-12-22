"""Streamlit AppTest integration tests for Phase 6 Q-Tac-Toe web application."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app import _build_export_records, _records_to_csv

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def _click_button_by_key(at: AppTest, key: str, timeout: int = 30) -> AppTest:
    btn = at.button(key=key)
    btn.click()
    return at.run(timeout=timeout)


class TestAppStartupAndNavigation:
    def test_startup_renders_home_without_errors(self):
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        assert not at.exception
        assert at.session_state["page"] == "Home"
        md_joined = "\n".join(m.value for m in at.markdown)
        assert "Where Strategy Meets Quantum Mechanics" in md_joined
        assert "Superposition" in md_joined
        assert "Quantum Measurement" in md_joined

    def test_home_cta_buttons_navigate_and_set_mode(self):
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        at = _click_button_by_key(at, "home_play_quantum")
        assert not at.exception
        assert at.session_state["page"] == "Play Game"
        assert at.session_state["game_mode"] == "Quantum Mode"

        # Return Home via sidebar radio and test Classical CTA
        at.radio(key="sidebar_nav_radio").set_value("Home").run(timeout=30)
        at = _click_button_by_key(at, "home_play_classical")
        assert not at.exception
        assert at.session_state["page"] == "Play Game"
        assert at.session_state["game_mode"] == "Classical Mode"

        # Return Home and test Quantum Lab CTA
        at.radio(key="sidebar_nav_radio").set_value("Home").run(timeout=30)
        at = _click_button_by_key(at, "home_open_lab")
        assert not at.exception
        assert at.session_state["page"] == "Quantum Lab"

    @pytest.mark.parametrize(
        "page",
        ["Home", "Play Game", "Quantum Lab", "Game Analytics", "How to Play", "About Project"],
    )
    def test_all_pages_render_without_exception(self, page):
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        at.radio(key="sidebar_nav_radio").set_value(page).run(timeout=30)
        assert not at.exception
        assert at.session_state["page"] == page


class TestClassicalModeUI:
    def test_classical_win_restart_and_analytics_update(self):
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        at = _click_button_by_key(at, "home_play_classical")

        # X wins top row: 0, 3, 1, 4, 2
        for cell in (0, 3, 1, 4, 2):
            at = _click_button_by_key(at, f"c_cell_{cell}")
            assert not at.exception

        c_game = at.session_state["classical_game"]
        assert c_game.winner == "X"
        assert c_game.is_game_over() is True
        assert at.session_state["stats"]["x_wins"] == 1
        assert at.session_state["stats"]["total_classical_moves"] == 5

        # Restart resets board while preserving session win stats
        at = _click_button_by_key(at, "c_restart")
        assert not at.exception
        assert at.session_state["classical_game"].get_board_state() == [""] * 9
        assert at.session_state["classical_game"].current_player == "X"
        assert at.session_state["stats"]["x_wins"] == 1

    def test_classical_draw_flow(self):
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        at = _click_button_by_key(at, "home_play_classical")

        for cell in (0, 1, 2, 4, 3, 5, 7, 6, 8):
            at = _click_button_by_key(at, f"c_cell_{cell}")
            assert not at.exception

        c_game = at.session_state["classical_game"]
        assert c_game.check_draw() is True
        assert at.session_state["stats"]["draws"] == 1


class TestQuantumModeCollapseAndPersistenceUI:
    def test_quantum_selection_move_collapse_persistence_and_export(self):
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        at = _click_button_by_key(at, "home_play_quantum")

        # Move 1: X selects cells 0 and 1
        at = _click_button_by_key(at, "q_cell_0")
        at = _click_button_by_key(at, "q_cell_1")
        assert at.session_state["selected_cells"] == [0, 1]

        # Test Clear Selection
        at = _click_button_by_key(at, "q_clear")
        assert at.session_state["selected_cells"] == []

        # Re-select 0 and 1 and confirm
        at = _click_button_by_key(at, "q_cell_0")
        at = _click_button_by_key(at, "q_cell_1")
        at = _click_button_by_key(at, "q_confirm")
        assert not at.exception
        assert at.session_state["quantum_game"].current_player == "O"
        assert len(at.session_state["quantum_game"].get_pending_moves()) == 1

        # Persistence across page switches
        at.radio(key="sidebar_nav_radio").set_value("Game Analytics").run(timeout=30)
        assert not at.exception
        at.radio(key="sidebar_nav_radio").set_value("How to Play").run(timeout=30)
        assert not at.exception
        at.radio(key="sidebar_nav_radio").set_value("Play Game").run(timeout=30)
        assert not at.exception
        assert len(at.session_state["quantum_game"].get_pending_moves()) == 1

        # Move 2: O selects cells 1 and 2
        at = _click_button_by_key(at, "q_cell_1")
        at = _click_button_by_key(at, "q_cell_2")
        at = _click_button_by_key(at, "q_confirm")
        assert not at.exception
        assert at.session_state["quantum_game"].current_player == "X"
        assert len(at.session_state["quantum_game"].get_pending_moves()) == 2

        # Move 3: X selects cells 2 and 0 -> triggers automatic cycle collapse!
        at = _click_button_by_key(at, "q_cell_2")
        at = _click_button_by_key(at, "q_cell_0")
        at = _click_button_by_key(at, "q_confirm", timeout=120)
        assert not at.exception

        q_game = at.session_state["quantum_game"]
        assert len(q_game.get_collapse_history()) == 1
        assert len(q_game.get_pending_moves()) == 0
        assert at.session_state["stats"]["total_collapses"] == 1
        assert at.session_state["stats"]["total_cycles_detected"] == 1

        # Verify 3 distinct permanent marks on cells 0, 1, 2
        board = q_game.classical_game.board
        assert all(board[i] in ("X", "O") for i in (0, 1, 2))
        assert sum(1 for i in (0, 1, 2) if board[i] == "X") == 2
        assert sum(1 for i in (0, 1, 2) if board[i] == "O") == 1

        # Verify export helpers produce valid CSV and JSON
        records = _build_export_records(q_game)
        assert len(records) == 3
        csv_text = _records_to_csv(records)
        assert "move_number,player,kind" in csv_text
        assert "collapsed" in csv_text
        json_text = json.dumps(records)
        assert json.loads(json_text)[0]["move_number"] == 1

        # Restart resets board and pending state cleanly
        at = _click_button_by_key(at, "q_restart")
        assert not at.exception
        assert at.session_state["quantum_game"].classical_game.get_board_state() == [""] * 9
        assert at.session_state["last_collapse_event"] is None


class TestQuantumLabUI:
    @pytest.mark.parametrize(
        "experiment,shots",
        [
            ("Hadamard Gate (H)", 128),
            ("Superposition (2-Cell Q-Tac-Toe Move)", 256),
            ("Bell-State Entanglement", 512),
            ("Quantum Measurement", 1024),
        ],
    )
    def test_quantum_lab_experiments_run_real_qiskit_circuits(self, experiment, shots):
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        at.radio(key="sidebar_nav_radio").set_value("Quantum Lab").run(timeout=30)
        at.selectbox(key="lab_experiment").set_value(experiment)
        at.selectbox(key="lab_shots").set_value(shots)
        at = _click_button_by_key(at, "lab_run")
        assert not at.exception

        res = at.session_state["lab_result"]
        assert res["experiment"] == experiment
        assert res["shots"] == shots
        assert sum(res["counts"].values()) == shots
        assert sum(res["probabilities"].values()) == pytest.approx(1.0, abs=1e-4)


class TestSessionIsolationAndIdempotency:
    def test_multiple_sessions_have_independent_game_states(self):
        s1 = AppTest.from_file(APP_PATH, default_timeout=30).run()
        s2 = AppTest.from_file(APP_PATH, default_timeout=30).run()

        s1 = _click_button_by_key(s1, "home_play_classical")
        s1 = _click_button_by_key(s1, "c_cell_0")
        assert s1.session_state["classical_game"].get_board_state()[0] == "X"
        # Session 2 must remain completely untouched
        assert s2.session_state["classical_game"].get_board_state() == [""] * 9
        assert s2.session_state["classical_game"].current_player == "X"

    def test_reruns_do_not_duplicate_moves_or_collapses(self):
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        at = _click_button_by_key(at, "home_play_quantum")
        at = _click_button_by_key(at, "q_cell_0")
        at = _click_button_by_key(at, "q_cell_1")
        at = _click_button_by_key(at, "q_confirm")
        assert len(at.session_state["quantum_game"].get_pending_moves()) == 1

        # Trigger two bare reruns
        at.run(timeout=30)
        at.run(timeout=30)
        assert not at.exception
        assert len(at.session_state["quantum_game"].get_pending_moves()) == 1
        assert at.session_state["quantum_game"].current_player == "O"

    def test_classical_and_quantum_modes_remain_independent(self):
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        at = _click_button_by_key(at, "home_play_quantum")
        at = _click_button_by_key(at, "q_cell_0")
        at = _click_button_by_key(at, "q_cell_1")
        at = _click_button_by_key(at, "q_confirm")

        # Switch to Classical Mode and win
        at.radio(key="play_mode_radio").set_value("Classical Mode").run(timeout=30)
        for cell in (0, 3, 1, 4, 2):
            at = _click_button_by_key(at, f"c_cell_{cell}")
        assert at.session_state["classical_game"].winner == "X"

        # Quantum Mode pending move must remain intact & game still active
        assert at.session_state["quantum_game"].game_over is False
        assert len(at.session_state["quantum_game"].get_pending_moves()) == 1

    def test_selecting_third_quantum_cell_shows_warning(self):
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        at = _click_button_by_key(at, "home_play_quantum")
        at = _click_button_by_key(at, "q_cell_0")
        at = _click_button_by_key(at, "q_cell_1")
        at = _click_button_by_key(at, "q_cell_2")
        assert at.session_state["selected_cells"] == [0, 1]
        assert at.warning
        assert "already selected 2 cells" in at.warning[0].value.lower()
