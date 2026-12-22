"""Automated pytest suite for Phase 5 QuantumGame collapse and full integration."""

from __future__ import annotations

import pytest

from quantum_game import CollapseResolutionError, QuantumGame, play_terminal


class TestMoveValidationAndTurns:
    def test_initial_state(self):
        game = QuantumGame()
        state = game.get_game_state()
        assert state["board"] == [""] * 9
        assert state["current_player"] == "X"
        assert state["pending_moves"] == []
        assert state["available_cells"] == list(range(9))
        assert state["game_over"] is False
        assert state["winner"] is None
        assert state["is_draw"] is False
        assert state["num_collapses"] == 0

    def test_valid_moves_switch_players_and_allow_shared_cells(self):
        game = QuantumGame()
        r1 = game.make_quantum_move(0, 1, seed=1)
        assert r1["success"] is True
        assert r1["cycle_detected"] is False
        assert game.current_player == "O"

        r2 = game.make_quantum_move(1, 2, seed=1)
        assert r2["success"] is True
        assert r2["cycle_detected"] is False
        assert game.current_player == "X"

        assert len(game.get_pending_moves()) == 2
        assert game.get_pending_marks_by_cell()[1] == ["X1", "O2"]

    @pytest.mark.parametrize(
        "cell_a,cell_b",
        [(-1, 2), (0, 9), (4, 4), ("0", 1), (1.5, 2), (True, 2), (0, False), (None, 3)],
    )
    def test_invalid_quantum_moves_rejected_without_switching_player(self, cell_a, cell_b):
        game = QuantumGame()
        res = game.make_quantum_move(cell_a, cell_b)
        assert res["success"] is False
        assert res["error"] is not None
        assert game.current_player == "X"
        assert game.get_pending_moves() == []

    def test_cannot_target_permanently_occupied_classical_cell(self):
        game = QuantumGame()
        game.make_quantum_move(3, 4, seed=42)
        game.make_quantum_move(3, 4, seed=42)  # Parallel cycle collapses cells 3 and 4
        assert game.classical_game.board[3] != ""
        assert game.classical_game.board[4] != ""

        player_before = game.current_player
        bad = game.make_quantum_move(0, 3)
        assert bad["success"] is False
        assert "occupied" in bad["error"].lower()
        assert game.current_player == player_before


class TestCycleCollapseAndOwnership:
    def test_standard_three_edge_cycle_collapse(self):
        game = QuantumGame()
        game.make_quantum_move(0, 1, seed=10)
        game.make_quantum_move(1, 2, seed=10)
        r3 = game.make_quantum_move(2, 0, seed=42)

        assert r3["success"] is True
        assert r3["cycle_detected"] is True
        event = r3["collapse_event"]
        assert event is not None
        assert event["cycle_type"] == "standard"
        assert event["cycle_cells"] == [0, 1, 2]
        assert event["cycle_moves"] == [1, 2, 3]
        assert event["component_moves"] == [1, 2, 3]

        resolved_cells = [rec["cell"] for rec in event["resolved_moves"]]
        assert len(set(resolved_cells)) == 3
        assert set(resolved_cells) == {0, 1, 2}

        # Ownership matches move metadata (X placed M1 and M3, O placed M2)
        board = game.classical_game.board
        for rec in event["resolved_moves"]:
            assert board[rec["cell"]] == rec["player"]
        assert sum(1 for c in (0, 1, 2) if board[c] == "X") == 2
        assert sum(1 for c in (0, 1, 2) if board[c] == "O") == 1

        # All moves collapsed, graph cleared, circuit snapshot preserved
        assert game.get_pending_moves() == []
        assert game.graph_engine.graph.number_of_edges() == 0
        assert len(game.get_circuit_snapshots()) == 1
        assert len(game.get_collapse_history()) == 1
        assert game.quantum_engine.get_available_ancillas() == 9

    def test_parallel_edge_cycle_collapse(self):
        game = QuantumGame()
        game.make_quantum_move(3, 4, seed=5)
        r2 = game.make_quantum_move(3, 4, seed=11)

        assert r2["cycle_detected"] is True
        event = r2["collapse_event"]
        assert event["cycle_type"] == "parallel"
        assert event["cycle_cells"] == [3, 4]
        assert event["cycle_moves"] == [1, 2]

        cells = [rec["cell"] for rec in event["resolved_moves"]]
        assert set(cells) == {3, 4}
        assert len(set(cells)) == 2
        board = game.classical_game.board
        assert {board[3], board[4]} == {"X", "O"}

    def test_connected_branch_resolution(self):
        game = QuantumGame()
        game.make_quantum_move(0, 1, seed=1)  # M1 X
        game.make_quantum_move(1, 2, seed=1)  # M2 O
        game.make_quantum_move(2, 5, seed=1)  # M3 X (branch)
        game.make_quantum_move(5, 8, seed=1)  # M4 O (branch)
        r5 = game.make_quantum_move(2, 0, seed=42)  # M5 X closes cycle [0,1,2]

        assert r5["cycle_detected"] is True
        event = r5["collapse_event"]
        assert event["cycle_cells"] == [0, 1, 2]
        assert event["component_cells"] == [0, 1, 2, 5, 8]
        assert event["component_moves"] == [1, 2, 3, 4, 5]

        resolved_cells = [rec["cell"] for rec in event["resolved_moves"]]
        assert len(set(resolved_cells)) == 5
        assert set(resolved_cells) == {0, 1, 2, 5, 8}
        assert game.get_pending_moves() == []

    def test_independent_component_preserved_across_collapse(self):
        game = QuantumGame()
        game.make_quantum_move(0, 1, seed=1)  # M1 X
        game.make_quantum_move(1, 2, seed=1)  # M2 O
        game.make_quantum_move(6, 7, seed=1)  # M3 X (independent!)
        r4 = game.make_quantum_move(2, 0, seed=9)  # M4 O closes cycle [0,1,2]

        assert r4["cycle_detected"] is True
        event = r4["collapse_event"]
        assert event["component_moves"] == [1, 2, 4]
        assert event["preserved_pending_moves"] == [3]

        pending = game.get_pending_moves()
        assert len(pending) == 1
        assert pending[0]["move_id"] == 3
        assert pending[0]["player"] == "X"
        assert (pending[0]["cell_a"], pending[0]["cell_b"]) == (6, 7)
        # Rebuilt active circuit compacted ancilla to 0 while keeping global move_id 3
        assert pending[0]["ancilla_qubit"] == 0
        assert game.graph_engine.graph.has_edge(6, 7, key=3)
        assert game.classical_game.board[6] == ""
        assert game.classical_game.board[7] == ""

    def test_multiple_consecutive_collapses_preserve_previous_marks(self):
        game = QuantumGame()
        # Collapse 1: parallel cycle on (0, 1)
        game.make_quantum_move(0, 1, seed=1)
        game.make_quantum_move(0, 1, seed=2)
        mark_0_after_c1 = game.classical_game.board[0]
        mark_1_after_c1 = game.classical_game.board[1]
        assert {mark_0_after_c1, mark_1_after_c1} == {"X", "O"}

        # Collapse 2: parallel cycle on (3, 4)
        game.make_quantum_move(3, 4, seed=3)
        game.make_quantum_move(3, 4, seed=4)
        assert game.classical_game.board[0] == mark_0_after_c1
        assert game.classical_game.board[1] == mark_1_after_c1
        assert {game.classical_game.board[3], game.classical_game.board[4]} == {"X", "O"}
        assert len(game.get_collapse_history()) == 2
        assert [m["move_id"] for m in game.get_move_log()] == [1, 2, 3, 4]


class TestCollisionResolutionSafetyAndFallback:
    def test_rejection_sampling_fallback_uses_qiskit_constrained_statevector(self, monkeypatch):
        game = QuantumGame()
        game.make_quantum_move(0, 1, seed=1)
        game.make_quantum_move(1, 2, seed=1)

        # Add M3 manually on circuit/graph to isolate measure_component test
        m3 = game.quantum_engine.apply_quantum_move("X", 2, 0, move_id=3)
        game.graph_engine.add_quantum_move(m3)
        comp_moves = game.quantum_engine.get_move_history()

        # Force colliding ancilla bitstring ('000' -> M1:1, M2:2, M3:0? Wait: '111'->0,1,2 is valid!)
        # For M1(0,1), M2(1,2), M3(2,0): bitstring '001' -> a0=1(0), a1=0(2), a2=0(0) -> collision on 0!
        def always_collide(shots=1, seed=None):
            return {
                "shots": 1,
                "seed": seed,
                "board_bitstrings": ["000000000"],
                "ancilla_bitstrings": ["000000001"],  # a0=1(cell 0), a1=0(cell 2), a2=0(cell 0)
                "combined_bitstrings": ["000000001 000000000"],
                "board_counts": {"000000000": 1},
                "ancilla_counts": {"000000001": 1},
                "counts": {"000000001 000000000": 1},
            }

        monkeypatch.setattr(game.quantum_engine, "simulate_circuit", always_collide)
        result = game.measure_component(comp_moves, seed=77, max_attempts=3)

        assert result["method"] == "constrained_statevector_fallback"
        assert result["rejected_attempts"] == 3
        assert len(result["rejected_samples"]) == 3
        assert result["fallback_bitstring"] is not None
        assigned = list(result["assignment"].values())
        assert len(set(assigned)) == 3
        assert set(assigned) == {0, 1, 2}

    def test_impossible_assignment_raises_without_corrupting_board(self):
        game = QuantumGame()
        # Add 3 moves restricted to cells {0, 1} (impossible for 3 distinct cells!)
        m1 = game.quantum_engine.apply_quantum_move("X", 0, 1, move_id=1)
        m2 = game.quantum_engine.apply_quantum_move("O", 0, 1, move_id=2)
        m3 = game.quantum_engine.apply_quantum_move("X", 0, 1, move_id=3)
        game.graph_engine.add_quantum_move(m1)
        game.graph_engine.add_quantum_move(m2)
        game.graph_engine.add_quantum_move(m3)

        assert game.get_feasible_assignments([m1, m2, m3]) == []
        board_before = game.classical_game.get_board_state()

        with pytest.raises(CollapseResolutionError, match="No feasible"):
            game.resolve_collapse(component_move_ids=[1, 2, 3])

        assert game.classical_game.get_board_state() == board_before

    def test_update_classical_board_is_atomic_and_blocks_overwrites(self):
        game = QuantumGame()
        game.update_classical_board([{"move_id": 1, "player": "X", "cell": 0}])

        # Attempting to commit cell 5 and overwrite cell 0 must fail atomically
        with pytest.raises(CollapseResolutionError, match="Cannot overwrite"):
            game.update_classical_board(
                [
                    {"move_id": 2, "player": "O", "cell": 5},
                    {"move_id": 3, "player": "X", "cell": 0},
                ]
            )
        assert game.classical_game.board[5] == ""
        assert game.classical_game.board[0] == "X"

        # Duplicate target cell inside same commit must also fail atomically
        with pytest.raises(CollapseResolutionError, match="Collision"):
            game.update_classical_board(
                [
                    {"move_id": 2, "player": "O", "cell": 4},
                    {"move_id": 3, "player": "X", "cell": 4},
                ]
            )
        assert game.classical_game.board[4] == ""


class TestWinnersDrawsEndgameAndReset:
    def test_winner_detection_row(self):
        game = QuantumGame()
        game.update_classical_board(
            [
                {"move_id": 1, "player": "X", "cell": 0},
                {"move_id": 3, "player": "X", "cell": 1},
                {"move_id": 5, "player": "X", "cell": 2},
            ]
        )
        assert game.check_winner() == "X"
        assert game.winning_line == (0, 1, 2)
        assert game.is_game_over() is True

    def test_simultaneous_winners_tie_break_by_earliest_latest_move_id(self):
        game = QuantumGame()
        # X wins top row (0,1,2) with latest move ID 4
        # O wins bottom row (6,7,8) with latest move ID 6
        game.update_classical_board(
            [
                {"move_id": 1, "player": "X", "cell": 0},
                {"move_id": 2, "player": "X", "cell": 1},
                {"move_id": 4, "player": "X", "cell": 2},
                {"move_id": 3, "player": "O", "cell": 6},
                {"move_id": 5, "player": "O", "cell": 7},
                {"move_id": 6, "player": "O", "cell": 8},
            ]
        )
        assert game.check_winner() == "X"
        assert game.winning_line == (0, 1, 2)
        assert "tie-break" in game.win_reason.lower()
        assert game.is_draw is False

    def test_simultaneous_winners_indistinguishable_results_in_draw(self):
        game = QuantumGame()
        # Both rows share identical latest move_id=5 (edge case check)
        game.classical_game.board = ["X", "X", "X", "", "", "", "O", "O", "O"]
        game.cell_move_ids = {0: 1, 1: 2, 2: 5, 6: 3, 7: 4, 8: 5}
        assert game.check_winner() is None
        assert game.check_draw() is True
        assert game.is_game_over() is True

    def test_draw_detection_full_board(self):
        game = QuantumGame()
        # X | O | X
        # X | O | O
        # O | X | X
        layout = [
            (0, "X"), (1, "O"), (2, "X"),
            (3, "X"), (4, "O"), (5, "O"),
            (6, "O"), (7, "X"), (8, "X"),
        ]
        game.update_classical_board(
            [{"move_id": i + 1, "player": p, "cell": c} for i, (c, p) in enumerate(layout)]
        )
        assert game.check_winner() is None
        assert game.check_draw() is True
        assert game.is_game_over() is True

    def test_final_remaining_cell_deterministic_classical_move(self):
        game = QuantumGame()
        # Fill 8 cells with no winner, leaving cell 8 empty
        layout = [
            (0, "X"), (1, "O"), (2, "X"),
            (3, "X"), (4, "O"), (5, "O"),
            (6, "O"), (7, "X"),
        ]
        game.update_classical_board(
            [{"move_id": i + 1, "player": p, "cell": c} for i, (c, p) in enumerate(layout)]
        )
        game.current_player = "X"
        assert game.get_available_cells() == [8]

        # Wrong cell rejected
        bad = game.make_classical_move(0)
        assert bad["success"] is False

        ok = game.make_classical_move(8)
        assert ok["success"] is True
        assert game.classical_game.board[8] == "X"
        assert game.is_game_over() is True
        assert game.is_draw is True

    def test_reset_game_restores_all_components(self):
        game = QuantumGame()
        game.make_quantum_move(0, 1, seed=1)
        game.make_quantum_move(0, 1, seed=2)
        assert len(game.get_collapse_history()) == 1

        game.reset_game()
        state = game.get_game_state()
        assert state["board"] == [""] * 9
        assert state["pending_moves"] == []
        assert state["num_collapses"] == 0
        assert state["total_moves"] == 0
        assert state["current_player"] == "X"
        assert state["available_ancillas"] == 9
        assert game.get_circuit_snapshots() == []

    def test_full_game_start_to_finish_no_stall(self):
        game = QuantumGame()
        seed = 100
        steps = 0
        while not game.is_game_over() and steps < 30:
            available = game.get_available_cells()
            if len(available) == 1 and not game.get_pending_moves():
                res = game.make_classical_move(available[0])
            else:
                res = game.make_quantum_move(available[0], available[1], seed=seed)
                seed += 7
            assert res["success"] is True
            steps += 1

        assert game.is_game_over() is True
        assert (game.winner in ("X", "O")) or game.is_draw is True
        assert len(game.get_pending_moves()) == 0


class TestTerminalRunner:
    def test_terminal_quantum_game_smoke_test(self, monkeypatch, capsys):
        # Just verify graceful start, invalid input handling, valid quantum move, and quit
        inputs = iter(["bad", "0 1", "q"])
        monkeypatch.setattr("builtins.input", lambda _: next(inputs))
        play_terminal()
        out = capsys.readouterr().out
        assert "Invalid input" in out
        assert "Thanks for playing!" in out


class TestPhase7EdgeCases:
    def test_mandatory_three_move_cycle_both_feasible_outcomes(self):
        # Outcome 000 (seed=0): M1(X)->1, M2(O)->2, M3(X)->0
        g0 = QuantumGame()
        g0.make_quantum_move(0, 1, seed=0)
        g0.make_quantum_move(1, 2, seed=0)
        r0 = g0.make_quantum_move(2, 0, seed=0)
        ev0 = r0["collapse_event"]
        assert ev0["measured_bitstring"] == "000"
        assert [(m["move_id"], m["player"], m["cell"]) for m in ev0["resolved_moves"]] == [
            (1, "X", 1),
            (2, "O", 2),
            (3, "X", 0),
        ]

        # Outcome 111 (seed=4): M1(X)->0, M2(O)->1, M3(X)->2
        g1 = QuantumGame()
        g1.make_quantum_move(0, 1, seed=4)
        g1.make_quantum_move(1, 2, seed=4)
        r1 = g1.make_quantum_move(2, 0, seed=4)
        ev1 = r1["collapse_event"]
        assert ev1["measured_bitstring"] == "111"
        assert [(m["move_id"], m["player"], m["cell"]) for m in ev1["resolved_moves"]] == [
            (1, "X", 0),
            (2, "O", 1),
            (3, "X", 2),
        ]

    def test_empty_circuit_compact_simulation_returns_zeros(self):
        from quantum_engine import QuantumEngine

        qe = QuantumEngine()
        res = qe.simulate_circuit(shots=16, seed=1)
        assert res["board_counts"] == {"000000000": 16}
        assert res["ancilla_counts"] == {"000000000": 16}
        assert res["shots"] == 16

    def test_quantum_engine_asymmetric_compact_mapping_matches_statevector(self):
        from quantum_engine import QuantumEngine

        qe = QuantumEngine()
        qe.apply_quantum_move("X", 2, 8)
        qe.apply_quantum_move("O", 5, 8)
        probs = qe.get_probabilities(target="ancilla")
        sim = qe.simulate_circuit(shots=512, seed=42)
        assert set(sim["ancilla_counts"].keys()) == set(probs.keys())
        for bits, board_bits in zip(sim["ancilla_bitstrings"], sim["board_bitstrings"]):
            a0 = QuantumEngine.get_qubit_bit(bits, 0)
            a1 = QuantumEngine.get_qubit_bit(bits, 1)
            active = QuantumEngine.get_active_cells_from_bitstring(board_bits)
            expected = set()
            expected ^= {2 if a0 == "1" else 8}
            expected ^= {5 if a1 == "1" else 8}
            assert set(active) == expected
