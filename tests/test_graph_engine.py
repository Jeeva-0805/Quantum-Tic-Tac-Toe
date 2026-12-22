"""Automated pytest suite for Phase 4 Entanglement Graph and Cycle Detection."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
import pytest

from graph_engine import GraphEngine
from quantum_engine import QuantumEngine
from visualization import plot_entanglement_graph


class TestGraphInitialization:
    def test_initial_graph_has_nine_nodes_and_no_edges(self):
        ge = GraphEngine()
        assert isinstance(ge.graph, nx.MultiGraph)
        assert sorted(ge.graph.nodes()) == list(range(9))
        assert ge.graph.number_of_edges() == 0
        state = ge.get_graph_state()
        assert state["nodes"] == list(range(9))
        assert state["num_pending_moves"] == 0
        assert state["has_cycle"] is False
        assert state["cycle_cells"] == []
        assert state["cycle_moves"] == []
        assert ge.get_connected_component() == []
        assert ge.get_component_moves() == []


class TestEdgeInsertionAndValidation:
    def test_edge_metadata_preserved(self):
        ge = GraphEngine()
        info = ge.add_quantum_move(
            move_id=7,
            player="X",
            cell_a=0,
            cell_b=4,
            ancilla_qubit=2,
            status="pending",
        )
        assert info["has_cycle"] is False
        assert ge.graph.has_edge(0, 4, key=7)
        attrs = ge.graph.get_edge_data(0, 4, key=7)
        assert attrs == {
            "move_id": 7,
            "player": "X",
            "cell_a": 0,
            "cell_b": 4,
            "ancilla_qubit": 2,
            "status": "pending",
        }

    def test_multiple_pending_moves_allowed_on_same_cell(self):
        ge = GraphEngine()
        r1 = ge.add_quantum_move(move_id=1, player="X", cell_a=0, cell_b=1, ancilla_qubit=0)
        r2 = ge.add_quantum_move(move_id=2, player="O", cell_a=1, cell_b=2, ancilla_qubit=1)
        assert r1["has_cycle"] is False
        assert r2["has_cycle"] is False
        assert ge.graph.number_of_edges() == 2

    @pytest.mark.parametrize(
        "cell_a,cell_b",
        [(-1, 2), (0, 9), (3, 3), ("0", 1), (1.5, 2), (True, 2), (0, False), (None, 4)],
    )
    def test_invalid_cell_indices_rejected(self, cell_a, cell_b):
        ge = GraphEngine()
        with pytest.raises(ValueError):
            ge.add_quantum_move(move_id=1, player="X", cell_a=cell_a, cell_b=cell_b)
        assert ge.graph.number_of_edges() == 0

    def test_duplicate_move_id_rejected(self):
        ge = GraphEngine()
        ge.add_quantum_move(move_id=1, player="X", cell_a=0, cell_b=1, ancilla_qubit=0)
        with pytest.raises(ValueError, match="Duplicate move_id"):
            ge.add_quantum_move(move_id=1, player="O", cell_a=2, cell_b=3, ancilla_qubit=1)
        assert ge.graph.number_of_edges() == 1

    def test_non_pending_status_and_invalid_player_rejected(self):
        ge = GraphEngine()
        with pytest.raises(ValueError):
            ge.add_quantum_move(
                move_id=1, player="Z", cell_a=0, cell_b=1, ancilla_qubit=0
            )
        with pytest.raises(ValueError):
            ge.add_quantum_move(
                move_id=1,
                player="X",
                cell_a=0,
                cell_b=1,
                ancilla_qubit=0,
                status="collapsed",
            )

    def test_rejects_moves_targeting_classical_cells(self):
        qe = QuantumEngine()
        ge = GraphEngine(qe)
        ge.mark_classical_cell(4)

        with pytest.raises(ValueError, match="classical"):
            ge.apply_quantum_move("X", 0, 4)

        # Rejected move must NOT consume an ancilla qubit on QuantumEngine
        assert qe.get_available_ancillas() == 9
        assert ge.graph.number_of_edges() == 0

        # Also rejects classical_cells passed dynamically
        with pytest.raises(ValueError, match="classical"):
            ge.apply_quantum_move("O", 2, 5, classical_cells=[2])
        assert qe.get_available_ancillas() == 9


class TestCycleDetection:
    def test_no_false_cycle_on_shared_cell_or_tree(self):
        ge = GraphEngine()
        ge.add_quantum_move(move_id=1, player="X", cell_a=0, cell_b=1, ancilla_qubit=0)
        ge.add_quantum_move(move_id=2, player="O", cell_a=1, cell_b=2, ancilla_qubit=1)
        info = ge.add_quantum_move(move_id=3, player="X", cell_a=1, cell_b=4, ancilla_qubit=2)
        assert info["has_cycle"] is False
        assert info["cycle_type"] is None
        assert ge.get_cycle_cells() == []
        assert ge.get_cycle_moves() == []

    def test_standard_three_cell_cycle(self):
        ge = GraphEngine()
        ge.add_quantum_move(move_id=1, player="X", cell_a=0, cell_b=1, ancilla_qubit=0)
        ge.add_quantum_move(move_id=2, player="O", cell_a=1, cell_b=2, ancilla_qubit=1)
        info = ge.add_quantum_move(move_id=3, player="X", cell_a=2, cell_b=0, ancilla_qubit=2)

        assert info["has_cycle"] is True
        assert info["cycle_type"] == "standard"
        assert ge.get_cycle_cells() == [0, 1, 2]
        assert ge.get_cycle_moves() == [1, 2, 3]
        assert ge.get_connected_component() == [0, 1, 2]

    def test_standard_four_cell_cycle(self):
        ge = GraphEngine()
        ge.add_quantum_move(move_id=1, player="X", cell_a=0, cell_b=1, ancilla_qubit=0)
        ge.add_quantum_move(move_id=2, player="O", cell_a=1, cell_b=4, ancilla_qubit=1)
        ge.add_quantum_move(move_id=3, player="X", cell_a=4, cell_b=3, ancilla_qubit=2)
        info = ge.add_quantum_move(move_id=4, player="O", cell_a=3, cell_b=0, ancilla_qubit=3)

        assert info["has_cycle"] is True
        assert info["cycle_type"] == "standard"
        assert ge.get_cycle_cells() == [0, 1, 3, 4]
        assert ge.get_cycle_moves() == [1, 2, 3, 4]

    def test_parallel_two_edge_cycle(self):
        ge = GraphEngine()
        ge.add_quantum_move(move_id=1, player="X", cell_a=3, cell_b=4, ancilla_qubit=0)
        info = ge.add_quantum_move(move_id=2, player="O", cell_a=3, cell_b=4, ancilla_qubit=1)

        assert info["has_cycle"] is True
        assert info["cycle_type"] == "parallel"
        assert ge.get_cycle_cells() == [3, 4]
        assert ge.get_cycle_moves() == [1, 2]
        assert ge.get_connected_component() == [3, 4]

    def test_independent_components_isolate_affected_cycle(self):
        ge = GraphEngine()
        # Component 1: cycle on [0, 1, 2]
        ge.add_quantum_move(move_id=1, player="X", cell_a=0, cell_b=1, ancilla_qubit=0)
        ge.add_quantum_move(move_id=2, player="O", cell_a=1, cell_b=2, ancilla_qubit=1)
        ge.add_quantum_move(move_id=3, player="X", cell_a=2, cell_b=0, ancilla_qubit=2)
        # Component 2: unrelated pending move on [6, 7]
        info = ge.add_quantum_move(move_id=4, player="O", cell_a=6, cell_b=7, ancilla_qubit=3)

        assert info["has_cycle"] is True
        assert ge.get_cycle_cells() == [0, 1, 2]
        assert ge.get_cycle_moves() == [1, 2, 3]
        assert ge.get_connected_component() == [0, 1, 2]
        assert [m["move_id"] for m in ge.get_component_moves()] == [1, 2, 3]

        comps = ge.get_independent_components()
        assert len(comps) == 2
        assert comps[0]["cells"] == [0, 1, 2]
        assert comps[0]["has_cycle"] is True
        assert comps[1]["cells"] == [6, 7]
        assert comps[1]["has_cycle"] is False

    def test_connected_branches_included_in_affected_component(self):
        ge = GraphEngine()
        # Cycle on [0, 1, 2]
        ge.add_quantum_move(move_id=1, player="X", cell_a=0, cell_b=1, ancilla_qubit=0)
        ge.add_quantum_move(move_id=2, player="O", cell_a=1, cell_b=2, ancilla_qubit=1)
        ge.add_quantum_move(move_id=3, player="X", cell_a=2, cell_b=0, ancilla_qubit=2)
        # Branches attached to cell 2
        ge.add_quantum_move(move_id=4, player="O", cell_a=2, cell_b=5, ancilla_qubit=3)
        info = ge.add_quantum_move(move_id=5, player="X", cell_a=5, cell_b=8, ancilla_qubit=4)

        assert info["has_cycle"] is True
        assert ge.get_cycle_cells() == [0, 1, 2]
        assert ge.get_cycle_moves() == [1, 2, 3]
        assert ge.get_connected_component() == [0, 1, 2, 5, 8]
        assert [m["move_id"] for m in ge.get_component_moves()] == [1, 2, 3, 4, 5]


class TestRemovalResetAndQuantumEngineIntegration:
    def test_remove_resolved_moves_preserves_unrelated_edges(self):
        ge = GraphEngine()
        ge.add_quantum_move(move_id=1, player="X", cell_a=3, cell_b=4, ancilla_qubit=0)
        ge.add_quantum_move(move_id=2, player="O", cell_a=3, cell_b=4, ancilla_qubit=1)
        ge.add_quantum_move(move_id=3, player="X", cell_a=6, cell_b=7, ancilla_qubit=2)

        assert ge.detect_cycle()["has_cycle"] is True

        # Remove only one edge from the parallel cycle
        removed = ge.remove_resolved_moves([2])
        assert [m["move_id"] for m in removed] == [2]
        assert ge.graph.has_edge(3, 4, key=1)
        assert not ge.graph.has_edge(3, 4, key=2)
        assert ge.graph.has_edge(6, 7, key=3)
        assert ge.detect_cycle()["has_cycle"] is False

    def test_reset_graph_clears_edges_and_classical_locks(self):
        ge = GraphEngine()
        ge.mark_classical_cell(0)
        ge.add_quantum_move(move_id=1, player="X", cell_a=1, cell_b=2, ancilla_qubit=0)
        ge.add_quantum_move(move_id=2, player="O", cell_a=1, cell_b=2, ancilla_qubit=1)
        ge.reset_graph()

        state = ge.get_graph_state()
        assert state["num_pending_moves"] == 0
        assert state["classical_cells"] == []
        assert state["has_cycle"] is False
        # Cell 0 is now available again
        ge.add_quantum_move(move_id=1, player="X", cell_a=0, cell_b=1, ancilla_qubit=0)
        assert ge.graph.number_of_edges() == 1

    def test_integration_with_quantum_engine(self):
        qe = QuantumEngine()
        ge = GraphEngine(qe)

        m1, c1 = ge.apply_quantum_move("X", 0, 1)
        m2, c2 = ge.apply_quantum_move("O", 1, 2)
        m3, c3 = ge.apply_quantum_move("X", 2, 0)

        assert (m1.move_id, m2.move_id, m3.move_id) == (1, 2, 3)
        assert (m1.ancilla_qubit, m2.ancilla_qubit, m3.ancilla_qubit) == (0, 1, 2)
        assert c1["has_cycle"] is False
        assert c2["has_cycle"] is False
        assert c3["has_cycle"] is True
        assert c3["cycle_type"] == "standard"
        assert c3["cycle_cells"] == [0, 1, 2]
        assert c3["cycle_moves"] == [1, 2, 3]
        assert qe.get_available_ancillas() == 6

    def test_sync_from_quantum_engine(self):
        qe = QuantumEngine()
        qe.apply_quantum_move("X", 4, 5)
        qe.apply_quantum_move("O", 4, 5)

        ge = GraphEngine(qe)
        info = ge.sync_from_quantum_engine()
        assert info["has_cycle"] is True
        assert info["cycle_type"] == "parallel"
        assert info["cycle_cells"] == [4, 5]
        assert info["cycle_moves"] == [1, 2]


class TestGraphVisualization:
    def test_plot_and_save_entanglement_graph(self, tmp_path):
        ge = GraphEngine()
        ge.add_quantum_move(move_id=1, player="X", cell_a=0, cell_b=1, ancilla_qubit=0)
        ge.add_quantum_move(move_id=2, player="O", cell_a=1, cell_b=2, ancilla_qubit=1)
        ge.add_quantum_move(move_id=3, player="X", cell_a=2, cell_b=0, ancilla_qubit=2)
        ge.add_quantum_move(move_id=4, player="O", cell_a=2, cell_b=5, ancilla_qubit=3)
        ge.add_quantum_move(move_id=5, player="X", cell_a=3, cell_b=4, ancilla_qubit=4)
        ge.add_quantum_move(move_id=6, player="O", cell_a=3, cell_b=4, ancilla_qubit=5)

        fig = plot_entanglement_graph(
            ge.graph,
            cycle_cells=ge.get_cycle_cells(),
            cycle_moves=ge.get_cycle_moves(),
            component_cells=ge.get_connected_component(),
        )
        assert fig is not None
        plt.close(fig)

        saved = ge.visualize_graph(
            title="Test Entanglement Graph",
            save_path="test_graph.png",
            output_dir=str(tmp_path),
        )
        assert saved.exists() and saved.stat().st_size > 0
