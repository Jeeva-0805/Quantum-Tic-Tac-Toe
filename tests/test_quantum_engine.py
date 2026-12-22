"""Automated pytest suite for Phase 3 Quantum Computing Engine and visualization."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pytest
from qiskit.quantum_info import Statevector

from quantum_engine import QuantumEngine, QuantumMove
from visualization import (
    circuit_to_text,
    plot_measurement_histogram,
    plot_probability_distribution,
    render_circuit_figure,
    save_circuit_diagram,
    save_measurement_histogram,
    save_probability_distribution,
)


class TestCircuitInitialization:
    def test_initial_registers_and_dimensions(self):
        engine = QuantumEngine()
        qc = engine.get_quantum_circuit()

        assert qc.num_qubits == 18
        assert qc.num_clbits == 18
        assert engine.board_qr.name == "board"
        assert engine.ancilla_qr.name == "ancilla"
        assert engine.board_cr.name == "c_board"
        assert engine.ancilla_cr.name == "c_ancilla"
        assert len(engine.board_qr) == 9
        assert len(engine.ancilla_qr) == 9
        assert len(engine.board_cr) == 9
        assert len(engine.ancilla_cr) == 9
        assert len(qc.data) == 0
        assert engine.get_move_history() == []
        assert engine.get_available_ancillas() == 9

    def test_get_quantum_circuit_returns_copy_by_default(self):
        engine = QuantumEngine()
        qc_copy = engine.get_quantum_circuit()
        qc_copy.h(0)
        assert len(engine.get_quantum_circuit().data) == 0

    @pytest.mark.parametrize("bad_board", [0, 4, 8, 10])
    def test_invalid_board_size_rejected(self, bad_board):
        with pytest.raises(ValueError):
            QuantumEngine(num_board_qubits=bad_board)

    @pytest.mark.parametrize("bad_ancilla", [0, -1, 10, True, "3"])
    def test_invalid_ancilla_capacity_rejected(self, bad_ancilla):
        with pytest.raises(ValueError):
            QuantumEngine(max_ancilla_qubits=bad_ancilla)


class TestQuantumMoveConstructionAndValidation:
    def test_single_move_gate_sequence_and_metadata(self):
        engine = QuantumEngine()
        move = engine.apply_quantum_move("X", 0, 4)

        assert isinstance(move, QuantumMove)
        assert move.move_id == 1
        assert move.player == "X"
        assert move.cell_a == 0
        assert move.cell_b == 4
        assert move.ancilla_qubit == 0
        assert move.status == "pending"
        assert move.resolved_cell is None
        assert move.measured_ancilla_bit is None
        assert engine.get_available_ancillas() == 8

        ops = engine.get_quantum_circuit().count_ops()
        assert ops["h"] == 1
        assert ops["cx"] == 2
        assert ops["x"] == 2
        assert ops["barrier"] == 1
        assert "measure" not in ops

    def test_move_history_returns_defensive_copies(self):
        engine = QuantumEngine()
        engine.apply_quantum_move("X", 1, 5)
        history = engine.get_move_history()
        history[0].player = "O"
        history[0].status = "collapsed"

        stored = engine.get_move_by_id(1)
        assert stored.player == "X"
        assert stored.status == "pending"

    @pytest.mark.parametrize(
        "player,cell_a,cell_b",
        [
            ("Z", 0, 1),
            ("x", 0, 1),
            ("", 0, 1),
            ("X", 3, 3),
            ("O", -1, 2),
            ("O", 0, 9),
            ("X", "0", 1),
            ("X", 1.5, 2),
            ("X", True, 2),
            ("X", 0, False),
            ("X", None, 4),
        ],
    )
    def test_invalid_quantum_moves_rejected(self, player, cell_a, cell_b):
        engine = QuantumEngine()
        with pytest.raises(ValueError):
            engine.apply_quantum_move(player, cell_a, cell_b)
        assert engine.get_move_history() == []
        assert engine.get_available_ancillas() == 9


class TestStatevectorProbabilitiesAndEntanglement:
    def test_isolated_move_exact_50_50_probabilities_and_valid_outcomes(self):
        engine = QuantumEngine()
        engine.apply_quantum_move("X", 0, 4)

        sv = engine.get_statevector()
        assert isinstance(sv, Statevector)

        probs_all = engine.get_probabilities(target="all")
        assert len(probs_all) == 2
        assert sum(probs_all.values()) == pytest.approx(1.0)

        observed_pairs = set()
        for full_bits, prob in probs_all.items():
            assert prob == pytest.approx(0.5)
            board_bits, anc_bits = engine.split_full_bitstring(full_bits)
            active_cells = engine.get_active_cells_from_bitstring(board_bits)
            anc_bit = engine.get_qubit_bit(anc_bits, 0)
            observed_pairs.add((anc_bit, tuple(active_cells)))

        # Ancilla restored orientation: |1> -> cell_a (0), |0> -> cell_b (4)
        assert observed_pairs == {("1", (0,)), ("0", (4,))}

    def test_bit_ordering_asymmetric_cells(self):
        engine = QuantumEngine()
        engine.apply_quantum_move("O", 2, 8)

        board_probs = engine.get_probabilities(target="board")
        assert len(board_probs) == 2

        active_sets = {
            tuple(engine.get_active_cells_from_bitstring(bits))
            for bits in board_probs.keys()
        }
        assert active_sets == {(2,), (8,)}
        for prob in board_probs.values():
            assert prob == pytest.approx(0.5)

        anc_probs = engine.get_probabilities(target="ancilla")
        assert set(anc_probs.keys()) == {"000000000", "000000001"}
        for prob in anc_probs.values():
            assert prob == pytest.approx(0.5)

    def test_invalid_probability_target_rejected(self):
        engine = QuantumEngine()
        with pytest.raises(ValueError):
            engine.get_probabilities(target="invalid")

    def test_overlapping_moves_entanglement_and_parity_behavior(self):
        """Two moves sharing cell 4 produce 4 equally likely basis states.

        When both moves select cell 4, two CNOTs on board[4] XOR back to |0>
        (parity encoding), proving why ancilla measurements + move metadata are
        essential for player ownership tracking.
        """
        engine = QuantumEngine()
        move_x = engine.apply_quantum_move("X", 0, 4)
        move_o = engine.apply_quantum_move("O", 4, 8)

        assert move_x.ancilla_qubit == 0
        assert move_o.ancilla_qubit == 1
        assert engine.get_available_ancillas() == 7

        probs = engine.get_probabilities(target="all")
        assert len(probs) == 4
        assert sum(probs.values()) == pytest.approx(1.0)

        by_ancilla = {}
        for full_bits, prob in probs.items():
            assert prob == pytest.approx(0.25)
            board_bits, anc_bits = engine.split_full_bitstring(full_bits)
            a0 = engine.get_qubit_bit(anc_bits, 0)
            a1 = engine.get_qubit_bit(anc_bits, 1)
            by_ancilla[(a0, a1)] = engine.get_active_cells_from_bitstring(board_bits)

        assert by_ancilla == {
            ("1", "1"): [0, 4],  # X->0, O->4
            ("1", "0"): [0, 8],  # X->0, O->8
            ("0", "1"): [],      # X->4, O->4 -> parity cancels board[4] to 0!
            ("0", "0"): [4, 8],  # X->4, O->8
        }


class TestSimulationAndSingleShotMeasurement:
    def test_1024_shot_statistical_simulation(self):
        engine = QuantumEngine()
        engine.apply_quantum_move("X", 0, 4)
        ops_before = engine.get_quantum_circuit().count_ops()

        sim = engine.simulate_circuit(shots=1024, seed=42)

        assert sim["shots"] == 1024
        assert len(sim["board_bitstrings"]) == 1024
        assert len(sim["ancilla_bitstrings"]) == 1024
        assert sum(sim["board_counts"].values()) == 1024
        assert sum(sim["ancilla_counts"].values()) == 1024
        assert sum(sim["counts"].values()) == 1024

        # Only valid alternative cells (0 or 4) appear
        valid_cells = {
            tuple(engine.get_active_cells_from_bitstring(bits))
            for bits in sim["board_counts"].keys()
        }
        assert valid_cells == {(0,), (4,)}

        # Reasonably close to 50/50 (~512 each; generous 3-sigma+ margin for stability)
        for count in sim["board_counts"].values():
            assert 430 <= count <= 594

        # Active circuit must remain completely unchanged (no measurements added)
        ops_after = engine.get_quantum_circuit().count_ops()
        assert ops_after == ops_before
        assert "measure" not in ops_after

    def test_combined_bitstrings_preserve_per_shot_correlation(self):
        engine = QuantumEngine()
        engine.apply_quantum_move("X", 1, 7)
        sim = engine.simulate_circuit(shots=128, seed=7)

        for board_bits, anc_bits in zip(sim["board_bitstrings"], sim["ancilla_bitstrings"]):
            anc_bit = engine.get_qubit_bit(anc_bits, 0)
            active = engine.get_active_cells_from_bitstring(board_bits)
            if anc_bit == "1":
                assert active == [1]
            else:
                assert active == [7]

    @pytest.mark.parametrize("bad_shots", [0, -5, 1.5, True, "100"])
    def test_invalid_shot_count_rejected(self, bad_shots):
        engine = QuantumEngine()
        with pytest.raises(ValueError):
            engine.simulate_circuit(shots=bad_shots)

    def test_measure_move_updates_metadata_without_mutating_circuit(self):
        engine = QuantumEngine()
        move = engine.apply_quantum_move("O", 3, 6)
        ops_before = engine.get_quantum_circuit().count_ops()

        result = engine.measure_move(move.move_id, seed=123)
        assert result["move_id"] == move.move_id
        assert result["player"] == "O"
        assert result["status"] == "collapsed"
        assert result["ancilla_bit"] in ("0", "1")
        expected_cell = 3 if result["ancilla_bit"] == "1" else 6
        assert result["resolved_cell"] == expected_cell

        updated = engine.get_move_by_id(move.move_id)
        assert updated.status == "collapsed"
        assert updated.resolved_cell == expected_cell
        assert updated.measured_ancilla_bit == result["ancilla_bit"]

        # Active circuit still has no measurement instructions
        assert engine.get_quantum_circuit().count_ops() == ops_before

    def test_measure_unknown_move_raises_key_error(self):
        engine = QuantumEngine()
        with pytest.raises(KeyError):
            engine.measure_move(99)


class TestResetAndAncillaCapacity:
    def test_ancilla_capacity_limit_enforced(self):
        engine = QuantumEngine()
        for i in range(9):
            player = "X" if i % 2 == 0 else "O"
            move = engine.apply_quantum_move(player, i, (i + 1) % 9)
            assert move.ancilla_qubit == i
            assert move.move_id == i + 1

        assert engine.get_available_ancillas() == 0
        with pytest.raises(RuntimeError):
            engine.apply_quantum_move("O", 0, 1)

    def test_reset_circuit_restores_initial_state(self):
        engine = QuantumEngine()
        engine.apply_quantum_move("X", 0, 4)
        engine.apply_quantum_move("O", 2, 6)
        engine.reset_circuit()

        assert len(engine.get_quantum_circuit().data) == 0
        assert engine.get_move_history() == []
        assert engine.get_available_ancillas() == 9

        next_move = engine.apply_quantum_move("X", 1, 3)
        assert next_move.move_id == 1
        assert next_move.ancilla_qubit == 0


class TestVisualizationHelpers:
    def test_text_and_matplotlib_rendering_and_saving(self, tmp_path):
        engine = QuantumEngine()
        engine.apply_quantum_move("X", 0, 4)

        text = circuit_to_text(engine.get_quantum_circuit(), idle_wires=False)
        assert "board_0" in text
        assert "board_4" in text
        assert "ancilla_0" in text

        assert engine.draw_circuit(output="text", idle_wires=False) == text

        fig_qc = render_circuit_figure(engine.get_quantum_circuit(), idle_wires=False, title="Test")
        assert fig_qc is not None
        plt.close(fig_qc)

        sim = engine.simulate_circuit(shots=64, seed=1)
        fig_hist = plot_measurement_histogram(sim["board_counts"])
        assert fig_hist is not None
        plt.close(fig_hist)

        probs = engine.get_probabilities(target="board")
        fig_prob = plot_probability_distribution(probs)
        assert fig_prob is not None
        plt.close(fig_prob)

        p1 = save_circuit_diagram(engine.get_quantum_circuit(), output_dir=tmp_path)
        p2 = save_measurement_histogram(sim["board_counts"], output_dir=tmp_path)
        p3 = save_probability_distribution(probs, output_dir=tmp_path)
        assert p1.exists() and p1.stat().st_size > 0
        assert p2.exists() and p2.stat().st_size > 0
        assert p3.exists() and p3.stat().st_size > 0
