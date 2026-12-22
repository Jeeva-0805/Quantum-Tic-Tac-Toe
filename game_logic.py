"""Core Classical Tic-Tac-Toe game logic and state management.

Phase 2 implements the playable 3x3 Classical Tic-Tac-Toe engine with full
board/player management, move validation, winner/draw detection, and an
interactive terminal test runner. Quantum gameplay extensions will build on
top of this module in later phases.
"""

from __future__ import annotations

from typing import List, Optional, Tuple


class TicTacToe:
    """Classical 3x3 Tic-Tac-Toe game engine.

    Board indices are laid out as::

        0 | 1 | 2
        ---------
        3 | 4 | 5
        ---------
        6 | 7 | 8
    """

    BOARD_SIZE: int = 9
    EMPTY: str = ""
    PLAYER_X: str = "X"
    PLAYER_O: str = "O"
    WINNING_COMBINATIONS: Tuple[Tuple[int, int, int], ...] = (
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
    )

    def __init__(self) -> None:
        self.board: List[str] = []
        self.current_player: str = self.PLAYER_X
        self.winner: Optional[str] = None
        self.winning_line: Optional[Tuple[int, int, int]] = None
        self.move_history: List[Tuple[str, int]] = []
        self.last_error: Optional[str] = None
        self.reset_game()

    def initialize_board(self) -> List[str]:
        """Initialize all nine board cells as empty and return the board."""
        self.board = [self.EMPTY] * self.BOARD_SIZE
        return self.board

    def validate_move(self, cell_index: int) -> bool:
        """Return True if placing a mark at ``cell_index`` is currently legal."""
        self.last_error = None

        if self.is_game_over():
            self.last_error = "Game is already over. Reset the game to play again."
            return False

        if isinstance(cell_index, bool) or not isinstance(cell_index, int):
            self.last_error = "Invalid move: cell index must be an integer from 0 to 8."
            return False

        if not (0 <= cell_index < self.BOARD_SIZE):
            self.last_error = f"Invalid move: cell index {cell_index} is out of range (0-8)."
            return False

        if self.board[cell_index] != self.EMPTY:
            self.last_error = (
                f"Invalid move: cell {cell_index} is already occupied by {self.board[cell_index]}."
            )
            return False

        return True

    def make_move(self, cell_index: int) -> bool:
        """Attempt to place the current player's mark at ``cell_index``.

        Returns ``True`` if the move was valid and applied, ``False`` otherwise.
        Automatically switches players after a valid non-terminal move.
        """
        if not self.validate_move(cell_index):
            return False

        self.board[cell_index] = self.current_player
        self.move_history.append((self.current_player, cell_index))

        if self.check_winner() is None and not self.check_draw():
            self.switch_player()

        return True

    def switch_player(self) -> str:
        """Switch the active player between X and O and return the new player."""
        self.current_player = (
            self.PLAYER_O if self.current_player == self.PLAYER_X else self.PLAYER_X
        )
        return self.current_player

    def check_winner(self) -> Optional[str]:
        """Check all rows, columns, and diagonals for a winner.

        Updates ``self.winner`` and ``self.winning_line`` and returns ``"X"``,
        ``"O"``, or ``None``.
        """
        for a, b, c in self.WINNING_COMBINATIONS:
            mark = self.board[a]
            if mark != self.EMPTY and mark == self.board[b] == self.board[c]:
                self.winner = mark
                self.winning_line = (a, b, c)
                return mark

        self.winner = None
        self.winning_line = None
        return None

    def check_draw(self) -> bool:
        """Return True if all cells are occupied and there is no winner."""
        if self.check_winner() is not None:
            return False
        return all(cell != self.EMPTY for cell in self.board)

    def get_available_moves(self) -> List[int]:
        """Return a list of indices for all currently empty cells."""
        return [idx for idx, cell in enumerate(self.board) if cell == self.EMPTY]

    def get_board_state(self) -> List[str]:
        """Return a copy of the current 9-cell board state."""
        return self.board.copy()

    def reset_game(self) -> None:
        """Reset the board and all game tracking attributes for a new match."""
        self.initialize_board()
        self.current_player = self.PLAYER_X
        self.winner = None
        self.winning_line = None
        self.move_history = []
        self.last_error = None

    def is_game_over(self) -> bool:
        """Return True if the game has ended in a win or a draw."""
        return self.check_winner() is not None or self.check_draw()

    def format_board(self, show_indices: bool = True) -> str:
        """Return a formatted ASCII representation of the 3x3 board."""
        rows = []
        for row in range(3):
            start = row * 3
            display_cells = []
            for idx in range(start, start + 3):
                cell = self.board[idx]
                if cell != self.EMPTY:
                    display_cells.append(cell)
                else:
                    display_cells.append(str(idx) if show_indices else " ")
            rows.append(" " + " | ".join(display_cells) + " ")
        return "\n-----------\n".join(rows)


def play_terminal() -> None:
    """Run an interactive terminal-based Classical Tic-Tac-Toe session."""
    game = TicTacToe()
    print("=== Q-Tac-Toe: Classical Tic-Tac-Toe (Terminal Mode) ===")
    print("Enter a cell index from 0 to 8 (or 'q' to quit).\n")

    while True:
        print(game.format_board(show_indices=True))
        print()

        while not game.is_game_over():
            try:
                raw_input_val = input(
                    f"Player {game.current_player}, choose a cell (0-8) or 'q' to quit: "
                ).strip()
            except (EOFError, KeyboardInterrupt):
                print("\nGame exited.")
                return

            if raw_input_val.lower() == "q":
                print("Thanks for playing!")
                return

            try:
                cell_index = int(raw_input_val)
            except ValueError:
                print("Invalid input: please enter an integer between 0 and 8.\n")
                continue

            if not game.make_move(cell_index):
                print(f"{game.last_error}\n")
                continue

            print()
            print(game.format_board(show_indices=True))
            print()

        winner = game.check_winner()
        if winner is not None:
            print(f"Player {winner} wins! Winning line: {game.winning_line}")
        else:
            print("It's a draw! All cells are occupied.")

        try:
            again = input("Play again? (y/n): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nGame exited.")
            return

        if again not in ("y", "yes"):
            print("Thanks for playing!")
            return

        game.reset_game()
        print("\n--- New Game ---\n")


if __name__ == "__main__":
    play_terminal()
