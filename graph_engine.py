"""Entanglement graph and cycle detection engine for Q-Tac-Toe using NetworkX.

Phase 4 implements:
- Undirected MultiGraph with 9 nodes representing board cells 0-8.
- Support for parallel quantum moves between the same pair of cells using
  unique edge keys equal to each move's ``move_id``.
- Integration with ``QuantumEngine`` (validating classical cell exclusions
  before allocating ancilla qubits).
- Automatic cycle detection after every move (both standard 3+ cell cycles via
  simple-graph projection + ``cycle_basis`` and 2-edge parallel cycles).
- Full connected component extraction (including branches outside the cycle),
  independent component tracking, and targeted removal of resolved move edges.
- Runnable demonstration covering 5 scenarios under ``__main__``.

Note: This graph tracks *logical dependencies* between quantum moves for game
collapse scheduling; it does not by itself prove physical quantum entanglement.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

import networkx as nx

from quantum_engine import QuantumEngine, QuantumMove


class GraphEngine:
    """NetworkX MultiGraph tracker for pending quantum moves and cycle detection."""

    BOARD_CELLS: int = 9
    VALID_PLAYERS: Tuple[str, str] = ("X", "O")

    def __init__(self, quantum_engine: Optional[QuantumEngine] = None) -> None:
        self.quantum_engine: Optional[QuantumEngine] = quantum_engine
        self.graph: nx.MultiGraph
        self.classical_cells: Set[int] = set()
        # Maps move_id -> (cell_a, cell_b) for O(1) lookup and safe removal
        self._move_index: Dict[int, Tuple[int, int]] = {}
        self._last_added_move_id: Optional[int] = None
        self._cycle_info: Dict[str, Any] = self._empty_cycle_info()
        self.initialize_graph()

    @staticmethod
    def _empty_cycle_info() -> Dict[str, Any]:
        return {
            "has_cycle": False,
            "cycle_type": None,
            "cycle_cells": [],
            "cycle_order": [],
            "cycle_moves": [],
            "component_cells": [],
            "component_moves": [],
        }

    def initialize_graph(self) -> nx.MultiGraph:
        """Create an empty 9-node undirected MultiGraph for cells 0-8."""
        self.graph = nx.MultiGraph()
        self.graph.add_nodes_from(range(self.BOARD_CELLS))
        self.classical_cells = set()
        self._move_index = {}
        self._last_added_move_id = None
        self._cycle_info = self._empty_cycle_info()
        return self.graph

    def reset_graph(self) -> None:
        """Reset all graph edges, classical cell locks, and cycle state."""
        self.initialize_graph()

    @staticmethod
    def _validate_cell(cell_index: Any, label: str) -> None:
        if isinstance(cell_index, bool) or not isinstance(cell_index, int):
            raise ValueError(f"{label} must be an integer between 0 and 8.")
        if not (0 <= cell_index < GraphEngine.BOARD_CELLS):
            raise ValueError(f"{label} ({cell_index}) is out of range (0-8).")

    def _validate_move_endpoints(
        self,
        cell_a: int,
        cell_b: int,
        classical_cells: Optional[Iterable[int]] = None,
    ) -> None:
        self._validate_cell(cell_a, "cell_a")
        self._validate_cell(cell_b, "cell_b")
        if cell_a == cell_b:
            raise ValueError("Quantum move endpoints must be distinct (cell_a != cell_b).")

        blocked = set(self.classical_cells)
        if classical_cells is not None:
            for c in classical_cells:
                self._validate_cell(c, "classical_cell")
                blocked.add(c)

        if cell_a in blocked:
            raise ValueError(
                f"Cell {cell_a} is permanently occupied by a classical mark."
            )
        if cell_b in blocked:
            raise ValueError(
                f"Cell {cell_b} is permanently occupied by a classical mark."
            )

    def mark_classical_cell(self, cell_index: int) -> None:
        """Mark a board cell as permanently occupied by a classical move."""
        self._validate_cell(cell_index, "cell_index")
        self.classical_cells.add(cell_index)

    def _extract_move_fields(
        self,
        move: Optional[QuantumMove],
        move_id: Optional[int],
        player: Optional[str],
        cell_a: Optional[int],
        cell_b: Optional[int],
        ancilla_qubit: Optional[int],
        status: str,
    ) -> Dict[str, Any]:
        if move is not None:
            if not isinstance(move, QuantumMove):
                raise TypeError("move must be a QuantumMove instance.")
            return {
                "move_id": move.move_id,
                "player": move.player,
                "cell_a": move.cell_a,
                "cell_b": move.cell_b,
                "ancilla_qubit": move.ancilla_qubit,
                "status": move.status,
            }

        if move_id is None or player is None or cell_a is None or cell_b is None:
            raise ValueError(
                "Provide either a QuantumMove object or move_id, player, cell_a, and cell_b."
            )
        return {
            "move_id": move_id,
            "player": player,
            "cell_a": cell_a,
            "cell_b": cell_b,
            "ancilla_qubit": ancilla_qubit,
            "status": status,
        }

    def add_quantum_move(
        self,
        move: Optional[QuantumMove] = None,
        *,
        move_id: Optional[int] = None,
        player: Optional[str] = None,
        cell_a: Optional[int] = None,
        cell_b: Optional[int] = None,
        ancilla_qubit: Optional[int] = None,
        status: str = "pending",
        classical_cells: Optional[Iterable[int]] = None,
    ) -> Dict[str, Any]:
        """Add a pending quantum move as a uniquely keyed edge and check for cycles.

        Accepts either a ``QuantumMove`` returned by ``QuantumEngine`` or explicit
        keyword metadata (``move_id``, ``player``, ``cell_a``, ``cell_b``, etc.).
        Returns the latest cycle detection result dictionary.
        """
        data = self._extract_move_fields(
            move, move_id, player, cell_a, cell_b, ancilla_qubit, status
        )

        mid = data["move_id"]
        if isinstance(mid, bool) or not isinstance(mid, int):
            raise ValueError("move_id must be an integer.")
        if mid in self._move_index:
            raise ValueError(f"Duplicate move_id {mid}: edge already exists in graph.")

        owner = data["player"]
        if owner not in self.VALID_PLAYERS:
            raise ValueError(f"Invalid player '{owner}'. Expected 'X' or 'O'.")

        if data["status"] != "pending":
            raise ValueError(
                f"Only pending quantum moves can be added to the graph (got '{data['status']}')."
            )

        ca = data["cell_a"]
        cb = data["cell_b"]
        self._validate_move_endpoints(ca, cb, classical_cells=classical_cells)

        edge_attrs = {
            "move_id": mid,
            "player": owner,
            "cell_a": ca,
            "cell_b": cb,
            "ancilla_qubit": data["ancilla_qubit"],
            "status": data["status"],
        }
        self.graph.add_edge(ca, cb, key=mid, **edge_attrs)
        self._move_index[mid] = (ca, cb)
        self._last_added_move_id = mid

        return self.detect_cycle()

    def apply_quantum_move(
        self,
        player: str,
        cell_a: int,
        cell_b: int,
        *,
        quantum_engine: Optional[QuantumEngine] = None,
        classical_cells: Optional[Iterable[int]] = None,
    ) -> Tuple[QuantumMove, Dict[str, Any]]:
        """Execute a quantum move on ``QuantumEngine``, track it, and detect cycles.

        Validates endpoints against permanently occupied classical cells *before*
        applying gates so rejected moves never consume an ancilla qubit.
        """
        q_engine = quantum_engine or self.quantum_engine
        if q_engine is None:
            raise RuntimeError("No QuantumEngine is attached to this GraphEngine.")

        if player not in self.VALID_PLAYERS:
            raise ValueError(f"Invalid player '{player}'. Expected 'X' or 'O'.")
        self._validate_move_endpoints(cell_a, cell_b, classical_cells=classical_cells)

        move = q_engine.apply_quantum_move(player, cell_a, cell_b)
        cycle_info = self.add_quantum_move(move, classical_cells=classical_cells)
        return move, cycle_info

    def sync_from_quantum_engine(
        self,
        quantum_engine: Optional[QuantumEngine] = None,
        classical_cells: Optional[Iterable[int]] = None,
    ) -> Dict[str, Any]:
        """Add any pending moves from ``quantum_engine`` not already in the graph."""
        q_engine = quantum_engine or self.quantum_engine
        if q_engine is None:
            raise RuntimeError("No QuantumEngine is attached to this GraphEngine.")

        for move in q_engine.get_move_history():
            if move.status == "pending" and move.move_id not in self._move_index:
                self.add_quantum_move(move, classical_cells=classical_cells)
        return self.detect_cycle()

    # ------------------------------------------------------------------
    # Cycle detection (handles both parallel 2-edge & standard 3+ cycles)
    # ------------------------------------------------------------------

    def _find_parallel_cycles(self) -> List[Tuple[List[int], List[int]]]:
        """Find all 2-edge cycles formed by parallel moves between the same pair."""
        found: List[Tuple[List[int], List[int]]] = []
        seen_pairs: Set[Tuple[int, int]] = set()
        for u, v in self.graph.edges():
            pair = (min(u, v), max(u, v))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            edge_dict = self.graph.get_edge_data(pair[0], pair[1]) or {}
            if len(edge_dict) >= 2:
                move_ids = sorted(int(k) for k in edge_dict.keys())
                # Prefer the two moves including the most recently added move if present
                if (
                    self._last_added_move_id is not None
                    and self._last_added_move_id in move_ids
                ):
                    other_ids = [m for m in move_ids if m != self._last_added_move_id]
                    cycle_moves = sorted([other_ids[0], self._last_added_move_id])
                else:
                    cycle_moves = move_ids[:2]
                found.append((list(pair), cycle_moves))
        return found

    def _build_simple_projection(self) -> nx.Graph:
        """Project the MultiGraph to a simple Graph for ``nx.cycle_basis``."""
        simple = nx.Graph()
        simple.add_nodes_from(self.graph.nodes())
        for u, v, key, data in self.graph.edges(keys=True, data=True):
            if not simple.has_edge(u, v):
                simple.add_edge(u, v, move_id=int(key), data=dict(data))
            elif (
                self._last_added_move_id is not None
                and int(key) == self._last_added_move_id
            ):
                simple[u][v]["move_id"] = int(key)
                simple[u][v]["data"] = dict(data)
        return simple

    def _find_standard_cycles(self) -> List[Tuple[List[int], List[int]]]:
        """Find simple cycles of length >= 3 using ``nx.cycle_basis``."""
        simple = self._build_simple_projection()
        basis = nx.cycle_basis(simple)
        cycles: List[Tuple[List[int], List[int]]] = []
        for node_cycle in basis:
            if len(node_cycle) < 3:
                continue
            move_ids: List[int] = []
            for idx in range(len(node_cycle)):
                a = node_cycle[idx]
                b = node_cycle[(idx + 1) % len(node_cycle)]
                move_ids.append(int(simple[a][b]["move_id"]))
            cycles.append((list(node_cycle), sorted(move_ids)))
        return cycles

    def detect_cycle(self) -> Dict[str, Any]:
        """Detect parallel-edge (2-edge) or standard (3+ cell) cycles in the graph.

        If multiple cycles exist, prefers the cycle containing the most recently
        added move. Also computes the full affected connected component including
        any branches attached to the cycle.
        """
        parallel_cycles = self._find_parallel_cycles()
        standard_cycles = self._find_standard_cycles()

        chosen: Optional[Tuple[str, List[int], List[int]]] = None

        # Prefer a cycle involving the most recently added move
        if self._last_added_move_id is not None:
            for cells, moves in parallel_cycles:
                if self._last_added_move_id in moves:
                    chosen = ("parallel", cells, moves)
                    break
            if chosen is None:
                for cells, moves in standard_cycles:
                    if self._last_added_move_id in moves:
                        chosen = ("standard", cells, moves)
                        break

        if chosen is None:
            if parallel_cycles:
                cells, moves = parallel_cycles[0]
                chosen = ("parallel", cells, moves)
            elif standard_cycles:
                cells, moves = standard_cycles[0]
                chosen = ("standard", cells, moves)

        if chosen is None:
            self._cycle_info = self._empty_cycle_info()
            return dict(self._cycle_info)

        cycle_type, cycle_order, cycle_moves = chosen
        cycle_cells = sorted(cycle_order)
        component_cells = self.get_connected_component(cycle_cells[0])
        component_moves = [m["move_id"] for m in self.get_component_moves(cycle_cells[0])]

        self._cycle_info = {
            "has_cycle": True,
            "cycle_type": cycle_type,
            "cycle_cells": cycle_cells,
            "cycle_order": list(cycle_order),
            "cycle_moves": sorted(cycle_moves),
            "component_cells": component_cells,
            "component_moves": component_moves,
        }
        return dict(self._cycle_info)

    def get_cycle_cells(self) -> List[int]:
        """Return sorted cell indices participating in the detected cycle."""
        return list(self._cycle_info["cycle_cells"])

    def get_cycle_moves(self) -> List[int]:
        """Return sorted move IDs forming the detected cycle."""
        return list(self._cycle_info["cycle_moves"])

    # ------------------------------------------------------------------
    # Connected components & edge removal
    # ------------------------------------------------------------------

    def get_connected_component(self, cell_index: Optional[int] = None) -> List[int]:
        """Return sorted cells in the connected component of ``cell_index``.

        When ``cell_index`` is ``None``, returns the connected component affected
        by the currently detected cycle (or ``[]`` if no cycle exists).
        """
        if cell_index is None:
            if not self._cycle_info["has_cycle"]:
                return []
            return list(self._cycle_info["component_cells"])

        self._validate_cell(cell_index, "cell_index")
        return sorted(nx.node_connected_component(self.graph, cell_index))

    def get_component_moves(self, cell_index: Optional[int] = None) -> List[Dict[str, Any]]:
        """Return metadata dicts (sorted by move_id) for moves in a component."""
        component_cells = set(self.get_connected_component(cell_index))
        if not component_cells:
            return []

        moves: List[Dict[str, Any]] = []
        for u, v, key, data in self.graph.edges(keys=True, data=True):
            if u in component_cells and v in component_cells:
                moves.append(dict(data))
        moves.sort(key=lambda item: item["move_id"])
        return moves

    def get_independent_components(
        self,
        include_isolated: bool = False,
    ) -> List[Dict[str, Any]]:
        """List all connected components along with their moves and cycle status."""
        components: List[Dict[str, Any]] = []
        for nodes in nx.connected_components(self.graph):
            sorted_nodes = sorted(nodes)
            sub = self.graph.subgraph(sorted_nodes)
            moves = [dict(data) for _, _, _, data in sub.edges(keys=True, data=True)]
            moves.sort(key=lambda item: item["move_id"])

            if not include_isolated and not moves:
                continue

            # Check if this component contains a parallel or simple cycle
            has_parallel = any(
                sub.number_of_edges(u, v) >= 2
                for u in sorted_nodes
                for v in sorted_nodes
                if u < v
            )
            simple_sub = nx.Graph()
            simple_sub.add_nodes_from(sorted_nodes)
            simple_sub.add_edges_from((u, v) for u, v in sub.edges())
            has_standard = len(nx.cycle_basis(simple_sub)) > 0

            components.append(
                {
                    "cells": sorted_nodes,
                    "moves": moves,
                    "move_ids": [m["move_id"] for m in moves],
                    "has_cycle": has_parallel or has_standard,
                }
            )

        components.sort(key=lambda comp: comp["cells"][0])
        return components

    def remove_resolved_moves(self, move_ids: Iterable[int]) -> List[Dict[str, Any]]:
        """Remove specific resolved edges using their unique ``move_id`` edge keys.

        Preserves all unrelated pending moves and re-runs cycle detection.
        """
        removed: List[Dict[str, Any]] = []
        for raw_id in move_ids:
            mid = int(raw_id)
            endpoints = self._move_index.get(mid)
            if endpoints is None:
                continue
            u, v = endpoints
            if self.graph.has_edge(u, v, key=mid):
                edge_data = dict(self.graph.get_edge_data(u, v, key=mid))
                self.graph.remove_edge(u, v, key=mid)
                removed.append(edge_data)
            self._move_index.pop(mid, None)
            if self._last_added_move_id == mid:
                self._last_added_move_id = None

        self.detect_cycle()
        return removed

    def get_graph_state(self) -> Dict[str, Any]:
        """Return a serializable snapshot of the graph and cycle detection state."""
        edges = [dict(data) for _, _, _, data in self.graph.edges(keys=True, data=True)]
        edges.sort(key=lambda item: item["move_id"])
        return {
            "nodes": sorted(self.graph.nodes()),
            "edges": edges,
            "num_pending_moves": len(edges),
            "classical_cells": sorted(self.classical_cells),
            "has_cycle": self._cycle_info["has_cycle"],
            "cycle_type": self._cycle_info["cycle_type"],
            "cycle_cells": list(self._cycle_info["cycle_cells"]),
            "cycle_moves": list(self._cycle_info["cycle_moves"]),
            "component_cells": list(self._cycle_info["component_cells"]),
            "component_moves": list(self._cycle_info["component_moves"]),
        }

    def visualize_graph(
        self,
        title: str = "Q-Tac-Toe Entanglement Dependency Graph",
        save_path: Optional[str] = None,
        output_dir: str = "screenshots",
    ) -> Any:
        """Render (and optionally save) the graph using ``visualization.py``."""
        from visualization import plot_entanglement_graph, save_entanglement_graph

        if save_path is not None:
            return save_entanglement_graph(
                self.graph,
                filename=save_path,
                output_dir=output_dir,
                title=title,
                cycle_cells=self._cycle_info["cycle_cells"],
                cycle_moves=self._cycle_info["cycle_moves"],
                component_cells=self._cycle_info["component_cells"],
                classical_cells=self.classical_cells,
            )

        return plot_entanglement_graph(
            self.graph,
            title=title,
            cycle_cells=self._cycle_info["cycle_cells"],
            cycle_moves=self._cycle_info["cycle_moves"],
            component_cells=self._cycle_info["component_cells"],
            classical_cells=self.classical_cells,
        )


def _print_scenario_summary(name: str, result: Dict[str, Any], image_path: Any) -> None:
    print(f"\n--- {name} ---")
    print(f"  has_cycle:       {result['has_cycle']}")
    print(f"  cycle_type:      {result['cycle_type']}")
    print(f"  cycle_cells:     {result['cycle_cells']}")
    print(f"  cycle_moves:     {result['cycle_moves']}")
    print(f"  component_cells: {result['component_cells']}")
    print(f"  component_moves: {result['component_moves']}")
    print(f"  saved plot:      {image_path}")


def run_phase4_demo() -> Dict[str, Dict[str, Any]]:
    """Run all 5 Phase 4 entanglement-graph & cycle-detection demonstration scenarios."""
    import matplotlib

    matplotlib.use("Agg")

    print("=== Q-Tac-Toe Phase 4: Entanglement Graph & Cycle Detection Demo ===")
    print(
        "Note: This graph models logical dependencies between quantum moves;\n"
        "it does not independently prove physical quantum entanglement."
    )

    results: Dict[str, Dict[str, Any]] = {}

    # Scenario 1 — No cycle
    q1 = QuantumEngine()
    g1 = GraphEngine(q1)
    g1.apply_quantum_move("X", 0, 1)
    r1 = g1.apply_quantum_move("O", 1, 2)[1]
    p1 = g1.visualize_graph(
        title="Scenario 1: No Cycle — X(0,1), O(1,2)",
        save_path="phase4_scenario1_no_cycle.png",
    )
    _print_scenario_summary("Scenario 1 — No Cycle", r1, p1)
    results["scenario1"] = r1

    # Scenario 2 — Standard cycle (3 cells)
    q2 = QuantumEngine()
    g2 = GraphEngine(q2)
    g2.apply_quantum_move("X", 0, 1)
    g2.apply_quantum_move("O", 1, 2)
    r2 = g2.apply_quantum_move("X", 2, 0)[1]
    p2 = g2.visualize_graph(
        title="Scenario 2: Standard Cycle — Cells [0, 1, 2]",
        save_path="phase4_scenario2_standard_cycle.png",
    )
    _print_scenario_summary("Scenario 2 — Standard Cycle", r2, p2)
    results["scenario2"] = r2

    # Scenario 3 — Parallel-edge cycle (2 edges)
    q3 = QuantumEngine()
    g3 = GraphEngine(q3)
    g3.apply_quantum_move("X", 3, 4)
    r3 = g3.apply_quantum_move("O", 3, 4)[1]
    p3 = g3.visualize_graph(
        title="Scenario 3: Parallel-Edge Cycle — X(3,4) & O(3,4)",
        save_path="phase4_scenario3_parallel_cycle.png",
    )
    _print_scenario_summary("Scenario 3 — Parallel-Edge Cycle", r3, p3)
    results["scenario3"] = r3

    # Scenario 4 — Independent components
    q4 = QuantumEngine()
    g4 = GraphEngine(q4)
    g4.apply_quantum_move("X", 0, 1)
    g4.apply_quantum_move("O", 1, 2)
    g4.apply_quantum_move("X", 2, 0)
    r4 = g4.apply_quantum_move("O", 6, 7)[1]
    p4 = g4.visualize_graph(
        title="Scenario 4: Independent Components — Cycle [0,1,2] vs Pending O(6,7)",
        save_path="phase4_scenario4_independent_components.png",
    )
    _print_scenario_summary("Scenario 4 — Independent Components", r4, p4)
    print(f"  independent components: {g4.get_independent_components()}")
    results["scenario4"] = r4

    # Scenario 5 — Connected branches outside the cycle
    q5 = QuantumEngine()
    g5 = GraphEngine(q5)
    g5.apply_quantum_move("X", 0, 1)
    g5.apply_quantum_move("O", 1, 2)
    g5.apply_quantum_move("X", 2, 0)
    g5.apply_quantum_move("O", 2, 5)
    r5 = g5.apply_quantum_move("X", 5, 8)[1]
    p5 = g5.visualize_graph(
        title="Scenario 5: Cycle [0,1,2] with Connected Branch (2-5-8)",
        save_path="phase4_scenario5_connected_branches.png",
    )
    _print_scenario_summary("Scenario 5 — Connected Branches", r5, p5)
    results["scenario5"] = r5

    return results


if __name__ == "__main__":
    run_phase4_demo()
