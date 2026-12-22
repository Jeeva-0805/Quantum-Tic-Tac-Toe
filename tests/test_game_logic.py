"""Automated pytest suite for Phase 2 Classical Tic-Tac-Toe game logic."""

import pytest

from game_logic import TicTacToe, play_terminal


class TestBoardInitialization:
    def test_initial_board_state(self):
        game = TicTacToe()
        assert len(game.board) == 9
        assert game.get_board_state() == [""] * 9
        assert game.current_player == "X"
        assert game.winner is None
        assert game.winning_line is None
        assert game.is_game_over() is False
        assert game.check_winner() is None
        assert game.check_draw() is False
        assert game.get_available_moves() == list(range(9))
        assert game.move_history == []

    def test_initialize_board_clears_existing_cells(self):
        game = TicTacToe()
        game.make_move(0)
        board = game.initialize_board()
        assert board == [""] * 9
        assert game.get_available_moves() == list(range(9))

    def test_get_board_state_returns_copy(self):
        game = TicTacToe()
        snapshot = game.get_board_state()
        snapshot[0] = "X"
        assert game.board[0] == ""
        assert game.get_available_moves() == list(range(9))


class TestMoveValidationAndPlayerSwitching:
    def test_valid_move_places_mark_and_switches_player(self):
        game = TicTacToe()
        assert game.make_move(4) is True
        assert game.get_board_state()[4] == "X"
        assert game.current_player == "O"
        assert 4 not in game.get_available_moves()

        assert game.make_move(0) is True
        assert game.get_board_state()[0] == "O"
        assert game.current_player == "X"
        assert game.move_history == [("X", 4), ("O", 0)]

    def test_switch_player_toggles(self):
        game = TicTacToe()
        assert game.current_player == "X"
        assert game.switch_player() == "O"
        assert game.switch_player() == "X"

    @pytest.mark.parametrize("bad_index", [-1, -10, 9, 100, "0", 1.5, None, True, False])
    def test_invalid_cell_indices_rejected(self, bad_index):
        game = TicTacToe()
        assert game.validate_move(bad_index) is False
        assert game.make_move(bad_index) is False
        assert game.last_error is not None
        assert game.current_player == "X"
        assert game.get_available_moves() == list(range(9))

    def test_duplicate_cell_move_rejected(self):
        game = TicTacToe()
        assert game.make_move(2) is True
        assert game.current_player == "O"

        # Opponent cannot overwrite X's cell
        assert game.validate_move(2) is False
        assert game.make_move(2) is False
        assert game.get_board_state()[2] == "X"
        assert game.current_player == "O"
        assert "occupied" in game.last_error.lower()

        # Player X also cannot overwrite their own cell on a later turn
        assert game.make_move(3) is True
        assert game.current_player == "X"
        assert game.make_move(2) is False
        assert game.current_player == "X"


class TestWinnerAndDrawDetection:
    @pytest.mark.parametrize(
        "line",
        [
            # Rows
            (0, 1, 2),
            (3, 4, 5),
            (6, 7, 8),
            # Columns
            (0, 3, 6),
            (1, 4, 7),
            (2, 5, 8),
            # Diagonals
            (0, 4, 8),
            (2, 4, 6),
        ],
    )
    def test_player_x_wins_all_lines(self, line):
        game = TicTacToe()
        remaining = [i for i in range(9) if i not in line]
        o_moves = remaining[:2]

        # Interleave X's winning line with O's non-winning moves
        assert game.make_move(line[0]) is True
        assert game.make_move(o_moves[0]) is True
        assert game.make_move(line[1]) is True
        assert game.make_move(o_moves[1]) is True
        assert game.make_move(line[2]) is True

        assert game.check_winner() == "X"
        assert game.winner == "X"
        assert game.winning_line == line
        assert game.check_draw() is False
        assert game.is_game_over() is True

    @pytest.mark.parametrize(
        "line",
        [
            (0, 1, 2),
            (3, 4, 5),
            (6, 7, 8),
            (0, 3, 6),
            (1, 4, 7),
            (2, 5, 8),
            (0, 4, 8),
            (2, 4, 6),
        ],
    )
    def test_player_o_wins_all_lines(self, line):
        game = TicTacToe()
        # Pick 3 X moves that do not form a winning line themselves
        non_win_candidates = [i for i in range(9) if i not in line]
        x_moves = None
        for a in range(len(non_win_candidates)):
            for b in range(a + 1, len(non_win_candidates)):
                for c in range(b + 1, len(non_win_candidates)):
                    triple = {
                        non_win_candidates[a],
                        non_win_candidates[b],
                        non_win_candidates[c],
                    }
                    if all(not set(w).issubset(triple) for w in TicTacToe.WINNING_COMBINATIONS):
                        x_moves = sorted(triple)
                        break
                if x_moves is not None:
                    break
            if x_moves is not None:
                break

        assert x_moves is not None
        assert game.make_move(x_moves[0]) is True
        assert game.make_move(line[0]) is True
        assert game.make_move(x_moves[1]) is True
        assert game.make_move(line[1]) is True
        assert game.make_move(x_moves[2]) is True
        assert game.make_move(line[2]) is True

        assert game.check_winner() == "O"
        assert game.winning_line == line
        assert game.is_game_over() is True
        assert game.check_draw() is False

    def test_draw_detection(self):
        # Final board:
        # X | O | X
        # X | O | O
        # O | X | X
        moves = [0, 1, 2, 4, 3, 5, 7, 6, 8]
        game = TicTacToe()
        for cell in moves:
            assert game.make_move(cell) is True

        assert game.check_winner() is None
        assert game.check_draw() is True
        assert game.is_game_over() is True
        assert game.get_available_moves() == []

    def test_no_moves_allowed_after_win(self):
        game = TicTacToe()
        for cell in [0, 3, 1, 4, 2]:  # X wins top row
            assert game.make_move(cell) is True

        assert game.is_game_over() is True
        assert game.validate_move(5) is False
        assert game.make_move(5) is False
        assert game.get_board_state()[5] == ""
        assert "over" in game.last_error.lower()

    def test_no_moves_allowed_after_draw(self):
        game = TicTacToe()
        for cell in [0, 1, 2, 4, 3, 5, 7, 6, 8]:
            assert game.make_move(cell) is True

        assert game.validate_move(0) is False
        assert game.make_move(0) is False
        assert "over" in game.last_error.lower()


class TestResetAndFormatting:
    def test_reset_game_after_win(self):
        game = TicTacToe()
        for cell in [0, 3, 1, 4, 2]:
            game.make_move(cell)
        assert game.is_game_over() is True

        game.reset_game()
        assert game.get_board_state() == [""] * 9
        assert game.current_player == "X"
        assert game.winner is None
        assert game.winning_line is None
        assert game.move_history == []
        assert game.last_error is None
        assert game.is_game_over() is False
        assert game.make_move(4) is True

    def test_format_board_displays_marks_and_indices(self):
        game = TicTacToe()
        game.make_move(0)
        game.make_move(4)
        rendered = game.format_board(show_indices=True)
        assert "X | 1 | 2" in rendered
        assert "3 | O | 5" in rendered
        assert "6 | 7 | 8" in rendered


class TestTerminalRunner:
    def test_play_terminal_win_invalid_input_and_exit(self, monkeypatch, capsys):
        # Includes non-numeric, out-of-range, duplicate cell, then X wins (0,1,2), then 'n'
        inputs = iter(["abc", "9", "0", "0", "3", "1", "4", "2", "n"])
        monkeypatch.setattr("builtins.input", lambda _: next(inputs))

        play_terminal()
        out = capsys.readouterr().out
        assert "Invalid input" in out
        assert "out of range" in out
        assert "already occupied" in out
        assert "Player X wins!" in out
        assert "Thanks for playing!" in out

    def test_play_terminal_restart_then_draw(self, monkeypatch, capsys):
        # First game: X wins (0,1,2), restart 'y', second game: draw, then 'n'
        inputs = iter([
            "0", "3", "1", "4", "2", "y",
            "0", "1", "2", "4", "3", "5", "7", "6", "8", "n",
        ])
        monkeypatch.setattr("builtins.input", lambda _: next(inputs))

        play_terminal()
        out = capsys.readouterr().out
        assert "Player X wins!" in out
        assert "--- New Game ---" in out
        assert "It's a draw!" in out
