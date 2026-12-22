"""Integrated Quantum Tic-Tac-Toe game engine combining Phases 2, 3, and 4.

Phase 5 implements:
- ``QuantumGame`` integrating ``TicTacToe`` (classical board & win patterns),
  ``QuantumEngine`` (Qiskit 2.x circuit & ``StatevectorSampler``), and
  ``GraphEngine`` (NetworkX MultiGraph dependency tracking & cycle detection).
- Automatic component-level collapse on standard (3+) and parallel (2-edge) cycles.
- Hybrid quantum-classical collision-free resolution:
    1. Bounded single-shot rejection sampling with ``StatevectorSampler(shots=1)``.
    2. If rejection sampling hits ``max_attempts``, prepare and sample a Qiskit
       ``Statevector`` circuit over all feasible collision-free assignments with
       probabilities proportional to their original quantum probabilities.
    3. If no feasible assignment exists, raise a clear error without mutating
       the classical board or graph.
  NOTE: Constrained collision-free post-selection is a hybrid quantum-classical
  game rule, NOT a claim that collision-free post-selection occurs automatically
  in physical quantum mechanics.
- Active circuit compaction after each collapse (preserving global move IDs and
  unrelated pending moves while freeing ancilla qubits) plus historical circuit
  snapshots and full move/collapse logs.
- Simultaneous winner detection with earliest-latest-move-ID tie-breaking.
- Final deterministic classical move rule when only one empty cell remains.
- Playable terminal UI and Phase 5 demonstration script.

The Streamlit dashboard is intentionally deferred to a later phase.
"""

from __future__ import annotations

import copy
import math
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
from qiskit import QuantumCircuit
from qiskit.primitives import StatevectorSampler
from qiskit.quantum_info import Statevector

from game_logic import TicTacToe
from graph_engine import GraphEngine
from quantum_engine import QuantumEngine, QuantumMove


class CollapseResolutionError(RuntimeError):
    """Raised when a collapsing component has no feasible collision-free assignment."""


class QuantumGame:
    """Full Quantum Tic-Tac-Toe engine managing board, circuit, graph, and collapse."""

    DEFAULT_MAX_ATTEMPTS: int = 32
    GATE_SEQUENCE: Tuple[str, ...] = ("H", "CNOT(anc->cell_a)", "X", "CNOT(anc->cell_b)", "X")

    def __init__(self) -> None:
        self.classical_game: TicTacToe = TicTacToe()
        self.quantum_engine: QuantumEngine = QuantumEngine()
        self.graph_engine: GraphEngine = GraphEngine(self.quantum_engine)

        self.current_player: str = TicTacToe.PLAYER_X
        self.winner: Optional[str] = None
        self.winning_line: Optional[Tuple[int, int, int]] = None
        self.winning_lines_all: List[Dict[str, Any]] = []
        self.win_reason: Optional[str] = None
        self.is_draw: bool = False
        self.draw_reason: Optional[str] = None
        self.game_over: bool = False
        self.last_error: Optional[str] = None

        self._next_move_id: int = 1
        self.cell_move_ids: Dict[int, int] = {}
        self.move_log: List[Dict[str, Any]] = []
        self.collapse_history: List[Dict[str, Any]] = []
        self.circuit_snapshots: List[Dict[str, Any]] = []

        self.start_game()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start_game(self) -> Dict[str, Any]:
        """Initialize or restart the game and return its starting state."""
        self.classical_game.reset_game()
        self.quantum_engine.reset_circuit()
        self.graph_engine = GraphEngine(self.quantum_engine)

        self.current_player = TicTacToe.PLAYER_X
        self.winner = None
        self.winning_line = None
        self.winning_lines_all = []
        self.win_reason = None
        self.is_draw = False
        self.draw_reason = None
        self.game_over = False
        self.last_error = None

        self._next_move_id = 1
        self.cell_move_ids = {}
        self.move_log = []
        self.collapse_history = []
        self.circuit_snapshots = []
        return self.get_game_state()

    def reset_game(self) -> Dict[str, Any]:
        """Reset all game components for a fresh match."""
        return self.start_game()

    def switch_player(self) -> str:
        """Toggle active player between X and O."""
        self.current_player = (
            TicTacToe.PLAYER_O
            if self.current_player == TicTacToe.PLAYER_X
            else TicTacToe.PLAYER_X
        )
        self.classical_game.current_player = self.current_player
        return self.current_player

    def get_available_cells(self) -> List[int]:
        """Return indices of cells not permanently occupied by a classical mark."""
        return self.classical_game.get_available_moves()

    def _occupied_classical_cells(self) -> Set[int]:
        return {
            idx
            for idx, mark in enumerate(self.classical_game.board)
            if mark != TicTacToe.EMPTY
        }

    # ------------------------------------------------------------------
    # Move validation & gameplay
    # ------------------------------------------------------------------

    def validate_quantum_move(self, cell_a: int, cell_b: int) -> bool:
        """Validate whether the current player may place a quantum move on ``(cell_a, cell_b)``."""
        self.last_error = None

        if self.game_over:
            self.last_error = "Game is already over. Reset the game to play again."
            return False

        for label, val in (("cell_a", cell_a), ("cell_b", cell_b)):
            if isinstance(val, bool) or not isinstance(val, int):
                self.last_error = f"Invalid {label}: must be an integer between 0 and 8."
                return False
            if not (0 <= val < TicTacToe.BOARD_SIZE):
                self.last_error = f"Invalid {label}: cell {val} is out of range (0-8)."
                return False

        if cell_a == cell_b:
            self.last_error = "Invalid quantum move: both selected cells must be different."
            return False

        if self.classical_game.board[cell_a] != TicTacToe.EMPTY:
            self.last_error = (
                f"Invalid move: cell {cell_a} is permanently occupied by "
                f"{self.classical_game.board[cell_a]}."
            )
            return False

        if self.classical_game.board[cell_b] != TicTacToe.EMPTY:
            self.last_error = (
                f"Invalid move: cell {cell_b} is permanently occupied by "
                f"{self.classical_game.board[cell_b]}."
            )
            return False

        return True

    def make_quantum_move(
        self,
        cell_a: int,
        cell_b: int,
        *,
        seed: Optional[int] = None,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    ) -> Dict[str, Any]:
        """Play a quantum superposition move for the current player.

        Sequence:
          1. Validate cells (reject permanently occupied classical cells & duplicates).
          2. Create the superposition move in ``QuantumEngine`` (global ``move_id``).
          3. Record move metadata and update ``GraphEngine``.
          4. If a cycle is detected, automatically run ``resolve_collapse()``.
          5. Evaluate winner / draw; handle stuck endgame if no 2-cell move remains.
          6. Switch active player if the game continues.
        """
        if not self.validate_quantum_move(cell_a, cell_b):
            return {
                "success": False,
                "error": self.last_error,
                "move": None,
                "cycle_detected": False,
                "collapse_event": None,
                "game_state": self.get_game_state(),
            }

        player = self.current_player
        move_id = self._next_move_id
        self._next_move_id += 1

        move = self.quantum_engine.apply_quantum_move(
            player, cell_a, cell_b, move_id=move_id
        )
        occupied = self._occupied_classical_cells()
        cycle_info = self.graph_engine.add_quantum_move(move, classical_cells=occupied)

        move_entry: Dict[str, Any] = {
            "move_id": move.move_id,
            "player": move.player,
            "kind": "quantum",
            "cell_a": move.cell_a,
            "cell_b": move.cell_b,
            "ancilla_qubit": move.ancilla_qubit,
            "gates": list(self.GATE_SEQUENCE),
            "status": "pending",
            "resolved_cell": None,
            "measured_ancilla_bit": None,
        }
        self.move_log.append(move_entry)

        collapse_event: Optional[Dict[str, Any]] = None
        cycle_detected = bool(cycle_info["has_cycle"])

        if cycle_detected:
            collapse_event = self.resolve_collapse(
                cycle_info=cycle_info,
                seed=seed,
                max_attempts=max_attempts,
            )

        self._evaluate_game_status()

        # Prevent stuck endgame: if game isn't over and no legal 2-cell quantum move
        # exists while pending moves remain, collapse remaining pending components.
        extra_collapses: List[Dict[str, Any]] = []
        if not self.game_over and len(self.get_available_cells()) < 2 and self.get_pending_moves():
            extra_collapses = self.resolve_remaining_pending_components(
                seed=None if seed is None else seed + 1000,
                max_attempts=max_attempts,
            )
            self._evaluate_game_status()

        if not self.game_over:
            self.switch_player()

        return {
            "success": True,
            "error": None,
            "move": copy.deepcopy(move_entry),
            "cycle_detected": cycle_detected,
            "cycle_info": copy.deepcopy(cycle_info),
            "collapse_event": collapse_event,
            "extra_collapses": extra_collapses,
            "game_state": self.get_game_state(),
        }

    def make_classical_move(self, cell_index: int) -> Dict[str, Any]:
        """Place the final deterministic classical mark when only one cell remains.

        Documented rule: when exactly 1 empty classical cell remains and no pending
        quantum moves exist, no 2-cell quantum superposition is possible, so the
        current player deterministically claims that final cell.
        """
        self.last_error = None
        if self.game_over:
            self.last_error = "Game is already over. Reset the game to play again."
            return {"success": False, "error": self.last_error, "game_state": self.get_game_state()}

        available = self.get_available_cells()
        if len(available) != 1:
            self.last_error = (
                "Classical final move is only allowed when exactly 1 cell remains "
                f"(currently {len(available)} available)."
            )
            return {"success": False, "error": self.last_error, "game_state": self.get_game_state()}

        if self.get_pending_moves():
            self.last_error = "Cannot make final classical move while pending quantum moves exist."
            return {"success": False, "error": self.last_error, "game_state": self.get_game_state()}

        if isinstance(cell_index, bool) or not isinstance(cell_index, int):
            self.last_error = "Invalid cell index: must be an integer between 0 and 8."
            return {"success": False, "error": self.last_error, "game_state": self.get_game_state()}

        if cell_index != available[0]:
            self.last_error = f"Only remaining unoccupied cell is {available[0]}."
            return {"success": False, "error": self.last_error, "game_state": self.get_game_state()}

        player = self.current_player
        move_id = self._next_move_id
        self._next_move_id += 1

        self.update_classical_board([{"move_id": move_id, "player": player, "cell": cell_index}])

        move_entry: Dict[str, Any] = {
            "move_id": move_id,
            "player": player,
            "kind": "classical",
            "cell_a": cell_index,
            "cell_b": None,
            "ancilla_qubit": None,
            "gates": [],
            "status": "collapsed",
            "resolved_cell": cell_index,
            "measured_ancilla_bit": None,
        }
        self.move_log.append(move_entry)

        self._evaluate_game_status()
        if not self.game_over:
            self.switch_player()

        return {
            "success": True,
            "error": None,
            "move": copy.deepcopy(move_entry),
            "cycle_detected": False,
            "collapse_event": None,
            "game_state": self.get_game_state(),
        }

    # ------------------------------------------------------------------
    # Cycle detection & hybrid collision-free collapse resolution
    # ------------------------------------------------------------------

    def detect_cycle(self) -> Dict[str, Any]:
        """Return the current cycle detection status from ``GraphEngine``."""
        return self.graph_engine.detect_cycle()

    def _get_component_quantum_moves(self, move_ids: Sequence[int]) -> List[QuantumMove]:
        id_set = set(int(mid) for mid in move_ids)
        moves = [
            m for m in self.quantum_engine.get_move_history() if m.move_id in id_set
        ]
        moves.sort(key=lambda m: m.move_id)
        return moves

    def _marginal_ancilla_probabilities(
        self, component_moves: Sequence[QuantumMove]
    ) -> Dict[Tuple[str, ...], float]:
        """Marginalize the exact active-circuit ancilla probabilities onto ``component_moves``."""
        anc_probs = self.quantum_engine.get_probabilities(
            target="ancilla", decimals=12, include_zeros=False
        )
        marginal: Dict[Tuple[str, ...], float] = {}
        for anc_bits, prob in anc_probs.items():
            key = tuple(
                QuantumEngine.get_qubit_bit(anc_bits, m.ancilla_qubit)
                for m in component_moves
            )
            marginal[key] = marginal.get(key, 0.0) + float(prob)
        return marginal

    def get_feasible_assignments(
        self,
        component_moves: Optional[Sequence[QuantumMove]] = None,
    ) -> List[Dict[str, Any]]:
        """Enumerate all valid collision-free cell assignments for a component.

        Rules enforced:
          - Each move occupies exactly one of ``cell_a`` (bit ``'1'``) or ``cell_b`` (bit ``'0'``).
          - No two moves in the component occupy the same cell.
          - No move lands on a cell already permanently occupied on the classical board.
        """
        if component_moves is None:
            cycle_info = self.detect_cycle()
            if not cycle_info["has_cycle"]:
                return []
            moves = self._get_component_quantum_moves(cycle_info["component_moves"])
        else:
            moves = sorted(component_moves, key=lambda m: m.move_id)

        if not moves:
            return []

        occupied = self._occupied_classical_cells()
        marginal_probs = self._marginal_ancilla_probabilities(moves)
        feasible: List[Dict[str, Any]] = []

        used_cells: Set[int] = set(occupied)
        current_assignment: Dict[int, int] = {}
        current_bits: Dict[int, str] = {}

        def _backtrack(idx: int) -> None:
            if idx == len(moves):
                bit_tuple = tuple(current_bits[m.move_id] for m in moves)
                # Little-endian string: first move in sorted order is rightmost bit
                le_bitstring = "".join(reversed(bit_tuple))
                feasible.append(
                    {
                        "assignment": dict(current_assignment),
                        "ancilla_bits": dict(current_bits),
                        "bitstring": le_bitstring,
                        "probability": float(marginal_probs.get(bit_tuple, 0.0)),
                    }
                )
                return

            move = moves[idx]
            # Order matches ancilla mapping: '1' -> cell_a, '0' -> cell_b
            for bit, target_cell in (("1", move.cell_a), ("0", move.cell_b)):
                if target_cell in used_cells:
                    continue
                used_cells.add(target_cell)
                current_assignment[move.move_id] = target_cell
                current_bits[move.move_id] = bit
                _backtrack(idx + 1)
                used_cells.remove(target_cell)
                current_assignment.pop(move.move_id, None)
                current_bits.pop(move.move_id, None)

        _backtrack(0)
        return feasible

    @staticmethod
    def _sample_constrained_statevector(
        feasible_assignments: Sequence[Dict[str, Any]],
        seed: Optional[int] = None,
    ) -> Tuple[Dict[str, Any], str]:
        """Prepare and sample a Qiskit ``Statevector`` circuit over feasible outcomes.

        Used strictly as the bounded-retry fallback when rejection sampling hits
        ``max_attempts``. Uses Qiskit ``QuantumCircuit.initialize`` +
        ``StatevectorSampler(shots=1)`` — never Python or NumPy random.
        """
        num_feasible = len(feasible_assignments)
        if num_feasible == 0:
            raise CollapseResolutionError("No feasible collision-free assignment exists.")

        probs = np.array(
            [max(0.0, float(item["probability"])) for item in feasible_assignments],
            dtype=np.float64,
        )
        total_prob = float(probs.sum())
        if total_prob <= 0.0:
            raise CollapseResolutionError(
                "Feasible assignments exist logically, but their quantum probability mass is zero."
            )
        normalized_probs = probs / total_prob

        num_qubits = max(1, math.ceil(math.log2(num_feasible))) if num_feasible > 1 else 1
        dim = 1 << num_qubits
        amplitudes = np.zeros(dim, dtype=np.complex128)
        for idx, p in enumerate(normalized_probs):
            amplitudes[idx] = math.sqrt(float(p))

        # Verify statevector normalization via Qiskit
        sv = Statevector(amplitudes)
        if not math.isclose(float(np.sum(np.abs(sv.data) ** 2)), 1.0, rel_tol=1e-9, abs_tol=1e-9):
            raise CollapseResolutionError("Fallback statevector failed normalization check.")

        qc_fallback = QuantumCircuit(num_qubits, name="ConstrainedCollapseFallback")
        qc_fallback.initialize(sv.data, list(range(num_qubits)))
        qc_fallback.measure_all()

        sampler = StatevectorSampler(seed=seed)
        pub_result = sampler.run([qc_fallback], shots=1).result()[0]
        sampled_bits = str(pub_result.data.meas.get_bitstrings()[0])
        chosen_idx = int(sampled_bits, 2)
        if chosen_idx >= num_feasible:
            raise CollapseResolutionError(
                f"Constrained fallback measured out-of-range index {chosen_idx} (>= {num_feasible})."
            )
        return feasible_assignments[chosen_idx], sampled_bits

    def measure_component(
        self,
        component_moves: Sequence[QuantumMove],
        *,
        seed: Optional[int] = None,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    ) -> Dict[str, Any]:
        """Measure a connected component with collision-free validation.

        1. Enumerate feasible assignments and verify at least one exists.
        2. Run up to ``max_attempts`` single-shot ``StatevectorSampler`` draws on
           the active quantum circuit, decoding ancilla qubits in little-endian
           order (``1 -> cell_a``, ``0 -> cell_b``).
        3. Accept the first collision-free assignment that avoids already occupied
           classical cells.
        4. If rejection sampling reaches ``max_attempts``, sample a normalized
           Qiskit ``Statevector`` prepared over the feasible outcomes.
        """
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1:
            raise ValueError("max_attempts must be a positive integer.")

        moves = sorted(component_moves, key=lambda m: m.move_id)
        if not moves:
            raise ValueError("component_moves must not be empty.")

        feasible = self.get_feasible_assignments(moves)
        if not feasible:
            move_ids = [m.move_id for m in moves]
            raise CollapseResolutionError(
                f"No feasible collision-free assignment exists for moves {move_ids}."
            )

        occupied = self._occupied_classical_cells()
        rejected_samples: List[Dict[str, Any]] = []

        for attempt in range(max_attempts):
            attempt_seed = None if seed is None else seed + attempt
            sim = self.quantum_engine.simulate_circuit(shots=1, seed=attempt_seed)
            anc_bits_full = sim["ancilla_bitstrings"][0]
            board_bits_full = sim["board_bitstrings"][0]

            assignment: Dict[int, int] = {}
            move_anc_bits: Dict[int, str] = {}
            seen_cells: Set[int] = set()
            collision_cells: List[int] = []

            for move in moves:
                bit = QuantumEngine.get_qubit_bit(anc_bits_full, move.ancilla_qubit)
                chosen_cell = move.cell_a if bit == "1" else move.cell_b
                move_anc_bits[move.move_id] = bit
                assignment[move.move_id] = chosen_cell
                if chosen_cell in seen_cells or chosen_cell in occupied:
                    collision_cells.append(chosen_cell)
                seen_cells.add(chosen_cell)

            le_comp_bits = "".join(reversed([move_anc_bits[m.move_id] for m in moves]))

            if not collision_cells:
                return {
                    "method": "rejection_sampling",
                    "assignment": assignment,
                    "ancilla_bits": move_anc_bits,
                    "component_bitstring": le_comp_bits,
                    "full_ancilla_bitstring": anc_bits_full,
                    "full_board_bitstring": board_bits_full,
                    "rejected_attempts": len(rejected_samples),
                    "rejected_samples": rejected_samples,
                    "feasible_count": len(feasible),
                    "fallback_bitstring": None,
                }

            rejected_samples.append(
                {
                    "attempt": attempt + 1,
                    "component_bitstring": le_comp_bits,
                    "assignment": dict(assignment),
                    "collision_cells": sorted(set(collision_cells)),
                }
            )

        # Bounded retry limit reached -> Qiskit constrained Statevector fallback
        fallback_seed = None if seed is None else seed + max_attempts + 1
        chosen, fallback_bits = self._sample_constrained_statevector(
            feasible, seed=fallback_seed
        )
        return {
            "method": "constrained_statevector_fallback",
            "assignment": dict(chosen["assignment"]),
            "ancilla_bits": dict(chosen["ancilla_bits"]),
            "component_bitstring": chosen["bitstring"],
            "full_ancilla_bitstring": None,
            "full_board_bitstring": None,
            "rejected_attempts": len(rejected_samples),
            "rejected_samples": rejected_samples,
            "feasible_count": len(feasible),
            "fallback_bitstring": fallback_bits,
        }

    def update_classical_board(self, resolved_moves: Sequence[Dict[str, Any]]) -> List[str]:
        """Atomically commit resolved moves to the classical board.

        Validates every target cell before mutating any board slot so that a
        collision or overwrite error leaves the board completely unchanged.
        """
        target_cells: Set[int] = set()
        for entry in resolved_moves:
            cell = entry["cell"]
            player = entry["player"]
            if player not in (TicTacToe.PLAYER_X, TicTacToe.PLAYER_O):
                raise ValueError(f"Invalid player '{player}' in resolved move.")
            if isinstance(cell, bool) or not isinstance(cell, int) or not (0 <= cell < 9):
                raise ValueError(f"Invalid resolved cell '{cell}'.")
            if cell in target_cells:
                raise CollapseResolutionError(
                    f"Collision detected: multiple resolved moves target cell {cell}."
                )
            if self.classical_game.board[cell] != TicTacToe.EMPTY:
                raise CollapseResolutionError(
                    f"Cannot overwrite permanently occupied classical cell {cell} "
                    f"(already '{self.classical_game.board[cell]}')."
                )
            target_cells.add(cell)

        # Commit atomically once all checks pass
        for entry in resolved_moves:
            cell = entry["cell"]
            self.classical_game.board[cell] = entry["player"]
            self.cell_move_ids[cell] = int(entry["move_id"])
            self.graph_engine.mark_classical_cell(cell)

        return self.classical_game.get_board_state()

    def _rebuild_active_circuit_and_graph(self, remaining_moves: Sequence[QuantumMove]) -> None:
        """Compact the active ``QuantumEngine`` to contain only still-pending moves.

        Preserves every pending move's global ``move_id``, player ownership, and
        target cells while reassigning fresh ancilla indices starting at 0.
        """
        new_qe = QuantumEngine()
        occupied = self._occupied_classical_cells()

        new_ge = GraphEngine(new_qe)
        for cell in occupied:
            new_ge.mark_classical_cell(cell)

        sorted_remaining = sorted(remaining_moves, key=lambda m: m.move_id)
        updated_meta: Dict[int, QuantumMove] = {}
        for pending in sorted_remaining:
            rebuilt_move = new_qe.apply_quantum_move(
                pending.player,
                pending.cell_a,
                pending.cell_b,
                move_id=pending.move_id,
            )
            new_ge.add_quantum_move(rebuilt_move, classical_cells=occupied)
            updated_meta[rebuilt_move.move_id] = rebuilt_move

        # Keep move_log ancilla_qubit synchronized for still-pending moves
        for entry in self.move_log:
            if entry["status"] == "pending" and entry["move_id"] in updated_meta:
                entry["ancilla_qubit"] = updated_meta[entry["move_id"]].ancilla_qubit

        self.quantum_engine = new_qe
        self.graph_engine = new_ge

    def resolve_collapse(
        self,
        cycle_info: Optional[Dict[str, Any]] = None,
        *,
        component_move_ids: Optional[Sequence[int]] = None,
        seed: Optional[int] = None,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    ) -> Dict[str, Any]:
        """Measure and collapse the affected connected component atomically."""
        if component_move_ids is not None:
            target_move_ids = sorted(int(m) for m in component_move_ids)
            resolved_cycle_info = cycle_info or {
                "has_cycle": False,
                "cycle_type": "forced_endgame",
                "cycle_cells": [],
                "cycle_moves": [],
                "component_cells": [],
                "component_moves": target_move_ids,
            }
        else:
            resolved_cycle_info = cycle_info or self.detect_cycle()
            if not resolved_cycle_info["has_cycle"]:
                raise ValueError("Cannot resolve collapse: no cycle is currently detected.")
            target_move_ids = sorted(int(m) for m in resolved_cycle_info["component_moves"])

        component_moves = self._get_component_quantum_moves(target_move_ids)
        if not component_moves:
            raise ValueError(f"No pending quantum moves found for IDs {target_move_ids}.")

        # Save historical snapshot of the exact pre-collapse circuit & graph state
        pre_collapse_circuit = self.quantum_engine.get_quantum_circuit(copy=True)
        pre_collapse_graph_state = self.graph_engine.get_graph_state()

        # Measure component with bounded rejection sampling + Qiskit fallback
        measurement = self.measure_component(
            component_moves,
            seed=seed,
            max_attempts=max_attempts,
        )

        # Build atomic board updates using authoritative move metadata for ownership
        resolved_records: List[Dict[str, Any]] = []
        for move in component_moves:
            resolved_records.append(
                {
                    "move_id": move.move_id,
                    "player": move.player,
                    "cell_a": move.cell_a,
                    "cell_b": move.cell_b,
                    "ancilla_qubit": move.ancilla_qubit,
                    "ancilla_bit": measurement["ancilla_bits"][move.move_id],
                    "cell": measurement["assignment"][move.move_id],
                }
            )

        # Commit board atomically (raises without mutating board if invalid)
        board_after = self.update_classical_board(resolved_records)

        # Update move log records as collapsed
        collapsed_id_set = {r["move_id"] for r in resolved_records}
        by_id = {r["move_id"]: r for r in resolved_records}
        for entry in self.move_log:
            if entry["move_id"] in collapsed_id_set:
                rec = by_id[entry["move_id"]]
                entry["status"] = "collapsed"
                entry["resolved_cell"] = rec["cell"]
                entry["measured_ancilla_bit"] = rec["ancilla_bit"]

        # Remove resolved edges from graph & keep unrelated pending moves intact
        self.graph_engine.remove_resolved_moves(collapsed_id_set)
        remaining_moves = [
            m for m in self.quantum_engine.get_move_history() if m.move_id not in collapsed_id_set
        ]
        self._rebuild_active_circuit_and_graph(remaining_moves)

        # Evaluate winner/draw after collapse for logging
        self._evaluate_game_status()

        collapse_index = len(self.collapse_history) + 1
        snapshot = {
            "collapse_index": collapse_index,
            "cycle_info": copy.deepcopy(resolved_cycle_info),
            "circuit": pre_collapse_circuit,
            "graph_state": pre_collapse_graph_state,
        }
        self.circuit_snapshots.append(snapshot)

        event = {
            "collapse_index": collapse_index,
            "cycle_type": resolved_cycle_info.get("cycle_type"),
            "cycle_cells": list(resolved_cycle_info.get("cycle_cells", [])),
            "cycle_moves": list(resolved_cycle_info.get("cycle_moves", [])),
            "component_cells": sorted(
                {m.cell_a for m in component_moves} | {m.cell_b for m in component_moves}
            ),
            "component_moves": [m.move_id for m in component_moves],
            "method": measurement["method"],
            "measured_bitstring": measurement["component_bitstring"],
            "full_ancilla_bitstring": measurement["full_ancilla_bitstring"],
            "full_board_bitstring": measurement["full_board_bitstring"],
            "fallback_bitstring": measurement["fallback_bitstring"],
            "rejected_attempts": measurement["rejected_attempts"],
            "rejected_samples": measurement["rejected_samples"],
            "resolved_moves": resolved_records,
            "board_after": list(board_after),
            "winner": self.winner,
            "is_draw": self.is_draw,
            "preserved_pending_moves": [m.move_id for m in remaining_moves],
        }
        self.collapse_history.append(event)
        return copy.deepcopy(event)

    def resolve_remaining_pending_components(
        self,
        *,
        seed: Optional[int] = None,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    ) -> List[Dict[str, Any]]:
        """Resolve all remaining pending components so the game cannot stall."""
        events: List[Dict[str, Any]] = []
        step = 0
        while True:
            components = self.graph_engine.get_independent_components(include_isolated=False)
            if not components:
                break
            comp = components[0]
            comp_seed = None if seed is None else seed + step * 100
            event = self.resolve_collapse(
                cycle_info={
                    "has_cycle": comp["has_cycle"],
                    "cycle_type": "forced_endgame",
                    "cycle_cells": comp["cells"] if comp["has_cycle"] else [],
                    "cycle_moves": comp["move_ids"] if comp["has_cycle"] else [],
                    "component_cells": comp["cells"],
                    "component_moves": comp["move_ids"],
                },
                component_move_ids=comp["move_ids"],
                seed=comp_seed,
                max_attempts=max_attempts,
            )
            events.append(event)
            step += 1
        return events

    # ------------------------------------------------------------------
    # Winner & draw detection (with simultaneous tie-break rule)
    # ------------------------------------------------------------------

    def _find_all_winning_lines(self) -> List[Dict[str, Any]]:
        """Return every 3-in-a-row line on the classical board with its latest move ID."""
        lines: List[Dict[str, Any]] = []
        board = self.classical_game.board
        for combo in TicTacToe.WINNING_COMBINATIONS:
            a, b, c = combo
            mark = board[a]
            if mark != TicTacToe.EMPTY and mark == board[b] == board[c]:
                move_ids = [self.cell_move_ids.get(idx, 0) for idx in combo]
                lines.append(
                    {
                        "player": mark,
                        "line": combo,
                        "move_ids": move_ids,
                        "latest_move_id": max(move_ids),
                    }
                )
        return lines

    def _evaluate_game_status(self) -> Optional[str]:
        """Evaluate wins (including simultaneous tie-breaking) and draws."""
        all_lines = self._find_all_winning_lines()
        self.winning_lines_all = all_lines

        x_lines = [ln for ln in all_lines if ln["player"] == TicTacToe.PLAYER_X]
        o_lines = [ln for ln in all_lines if ln["player"] == TicTacToe.PLAYER_O]

        self.winner = None
        self.winning_line = None
        self.win_reason = None
        self.is_draw = False
        self.draw_reason = None
        self.game_over = False

        if x_lines and not o_lines:
            best_x = min(x_lines, key=lambda ln: ln["latest_move_id"])
            self.winner = TicTacToe.PLAYER_X
            self.winning_line = best_x["line"]
            self.win_reason = "Three in a row."
            self.game_over = True
        elif o_lines and not x_lines:
            best_o = min(o_lines, key=lambda ln: ln["latest_move_id"])
            self.winner = TicTacToe.PLAYER_O
            self.winning_line = best_o["line"]
            self.win_reason = "Three in a row."
            self.game_over = True
        elif x_lines and o_lines:
            best_x = min(x_lines, key=lambda ln: ln["latest_move_id"])
            best_o = min(o_lines, key=lambda ln: ln["latest_move_id"])
            if best_x["latest_move_id"] < best_o["latest_move_id"]:
                self.winner = TicTacToe.PLAYER_X
                self.winning_line = best_x["line"]
                self.win_reason = (
                    f"Simultaneous win tie-break: X completed {best_x['line']} with earlier "
                    f"latest move M{best_x['latest_move_id']} vs O's M{best_o['latest_move_id']}."
                )
                self.game_over = True
            elif best_o["latest_move_id"] < best_x["latest_move_id"]:
                self.winner = TicTacToe.PLAYER_O
                self.winning_line = best_o["line"]
                self.win_reason = (
                    f"Simultaneous win tie-break: O completed {best_o['line']} with earlier "
                    f"latest move M{best_o['latest_move_id']} vs X's M{best_x['latest_move_id']}."
                )
                self.game_over = True
            else:
                self.winner = None
                self.winning_line = None
                self.is_draw = True
                self.draw_reason = (
                    "Simultaneous winning lines with identical latest move ID "
                    f"(M{best_x['latest_move_id']})."
                )
                self.game_over = True
        elif all(cell != TicTacToe.EMPTY for cell in self.classical_game.board):
            self.is_draw = True
            self.draw_reason = "All nine cells are occupied with no winning line."
            self.game_over = True

        # Keep classical_game attributes synchronized
        self.classical_game.winner = self.winner
        self.classical_game.winning_line = self.winning_line
        return self.winner

    def check_winner(self) -> Optional[str]:
        """Return ``'X'``, ``'O'``, or ``None`` after evaluating winning lines."""
        return self._evaluate_game_status()

    def check_draw(self) -> bool:
        """Return ``True`` if the game ended in a draw."""
        self._evaluate_game_status()
        return self.is_draw

    def is_game_over(self) -> bool:
        """Return ``True`` if a winner or draw has been decided."""
        self._evaluate_game_status()
        return self.game_over

    # ------------------------------------------------------------------
    # State getters & logs (for Streamlit / debugging)
    # ------------------------------------------------------------------

    def get_pending_moves(self) -> List[Dict[str, Any]]:
        """Return copies of all currently pending quantum moves."""
        return [copy.deepcopy(m) for m in self.move_log if m["status"] == "pending"]

    def get_pending_marks_by_cell(self) -> Dict[int, List[str]]:
        """Return mapping ``cell_index -> ['X1', 'O2', ...]`` for pending marks."""
        mapping: Dict[int, List[str]] = {idx: [] for idx in range(9)}
        for move in self.get_pending_moves():
            label = f"{move['player']}{move['move_id']}"
            mapping[move["cell_a"]].append(label)
            mapping[move["cell_b"]].append(label)
        return mapping

    def get_move_log(self) -> List[Dict[str, Any]]:
        """Return deep copies of the full chronological move log."""
        return copy.deepcopy(self.move_log)

    def get_collapse_history(self) -> List[Dict[str, Any]]:
        """Return deep copies of all recorded collapse events."""
        return copy.deepcopy(self.collapse_history)

    def get_circuit_snapshots(self) -> List[Dict[str, Any]]:
        """Return pre-collapse circuit snapshots for historical visualization."""
        return [
            {
                "collapse_index": snap["collapse_index"],
                "cycle_info": copy.deepcopy(snap["cycle_info"]),
                "circuit": snap["circuit"].copy(),
                "graph_state": copy.deepcopy(snap["graph_state"]),
            }
            for snap in self.circuit_snapshots
        ]

    def get_game_state(self) -> Dict[str, Any]:
        """Return a complete snapshot of the synchronized quantum game state."""
        return {
            "board": self.classical_game.get_board_state(),
            "cell_move_ids": dict(self.cell_move_ids),
            "pending_moves": self.get_pending_moves(),
            "pending_by_cell": self.get_pending_marks_by_cell(),
            "available_cells": self.get_available_cells(),
            "current_player": self.current_player,
            "winner": self.winner,
            "winning_line": self.winning_line,
            "win_reason": self.win_reason,
            "is_draw": self.is_draw,
            "draw_reason": self.draw_reason,
            "game_over": self.game_over,
            "graph_state": self.graph_engine.get_graph_state(),
            "num_collapses": len(self.collapse_history),
            "total_moves": len(self.move_log),
            "available_ancillas": self.quantum_engine.get_available_ancillas(),
        }

    def format_board(self) -> str:
        """Return a formatted ASCII board showing classical marks and pending quantum marks."""
        pending_by_cell = self.get_pending_marks_by_cell()
        cell_texts: List[str] = []
        for idx in range(9):
            mark = self.classical_game.board[idx]
            if mark != TicTacToe.EMPTY:
                mid = self.cell_move_ids.get(idx)
                cell_texts.append(f"{mark}(M{mid})" if mid is not None else mark)
            elif pending_by_cell[idx]:
                cell_texts.append(",".join(pending_by_cell[idx]))
            else:
                cell_texts.append(str(idx))

        col_width = max(7, max(len(t) for t in cell_texts) + 2)
        rows = []
        sep = "+".join(["-" * col_width] * 3)
        for r in range(3):
            row_items = [cell_texts[r * 3 + c].center(col_width) for c in range(3)]
            rows.append("|".join(row_items))
        return f"\n{sep}\n".join(rows)


def _format_collapse_event(event: Dict[str, Any]) -> str:
    lines = [
        f"*** COLLAPSE #{event['collapse_index']} ({event['cycle_type']}) ***",
        f"  Cycle cells:       {event['cycle_cells']}",
        f"  Cycle moves:       {event['cycle_moves']}",
        f"  Affected cells:    {event['component_cells']}",
        f"  Affected moves:    {event['component_moves']}",
        f"  Resolution method: {event['method']}",
        f"  Measured bits:     {event['measured_bitstring']} (little-endian by move ID)",
        f"  Rejected attempts: {event['rejected_attempts']}",
        "  Resolved marks:",
    ]
    for rec in event["resolved_moves"]:
        lines.append(
            f"    M{rec['move_id']} ({rec['player']}): anc[{rec['ancilla_qubit']}]="
            f"{rec['ancilla_bit']} -> cell {rec['cell']}"
        )
    if event["preserved_pending_moves"]:
        lines.append(f"  Preserved pending: {event['preserved_pending_moves']}")
    return "\n".join(lines)


def play_terminal() -> None:
    """Run an interactive terminal-based Quantum Tic-Tac-Toe session."""
    game = QuantumGame()
    print("=== Q-Tac-Toe: Quantum Tic-Tac-Toe (Terminal Mode) ===")
    print("Each turn, pick two different available cells (e.g., '0 4').")
    print("When only 1 empty cell remains, enter that single cell index.")
    print("Enter 'q' to quit.\n")

    while True:
        while not game.is_game_over():
            print(game.format_board())
            available = game.get_available_cells()
            edges = game.graph_engine.get_graph_state()["edges"]
            edge_str = (
                ", ".join(f"M{e['move_id']}:{e['player']}({e['cell_a']}-{e['cell_b']})" for e in edges)
                if edges
                else "none"
            )
            print(f"\nCurrent Player:  {game.current_player}")
            print(f"Available Cells: {available}")
            print(f"Dependency Edges: {edge_str}")

            try:
                if len(available) == 1 and not game.get_pending_moves():
                    raw = input(
                        f"Player {game.current_player}, final cell ({available[0]}) or 'q': "
                    ).strip()
                    if raw.lower() == "q":
                        print("Thanks for playing!")
                        return
                    try:
                        cell = int(raw)
                    except ValueError:
                        print("Invalid input: enter an integer cell index.\n")
                        continue
                    outcome = game.make_classical_move(cell)
                else:
                    raw = input(
                        f"Player {game.current_player}, choose two cells 'a b' or 'q': "
                    ).strip()
                    if raw.lower() == "q":
                        print("Thanks for playing!")
                        return
                    parts = raw.replace(",", " ").split()
                    if len(parts) != 2:
                        print("Invalid input: please enter exactly two cell indices (e.g., '0 4').\n")
                        continue
                    try:
                        cell_a, cell_b = int(parts[0]), int(parts[1])
                    except ValueError:
                        print("Invalid input: cell indices must be integers between 0 and 8.\n")
                        continue
                    outcome = game.make_quantum_move(cell_a, cell_b)
            except (EOFError, KeyboardInterrupt):
                print("\nGame exited.")
                return

            if not outcome["success"]:
                print(f"Error: {outcome['error']}\n")
                continue

            if outcome.get("cycle_detected"):
                print("\nCycle detected! Triggering quantum collapse...")
                print(_format_collapse_event(outcome["collapse_event"]))
            for extra in outcome.get("extra_collapses", []):
                print("\nResolving remaining pending component to complete game...")
                print(_format_collapse_event(extra))
            print()

        print(game.format_board())
        print()
        if game.winner is not None:
            print(f"Winner: Player {game.winner}! Winning line: {game.winning_line}")
            if game.win_reason:
                print(f"Reason: {game.win_reason}")
        else:
            print("Result: Draw!")
            if game.draw_reason:
                print(f"Reason: {game.draw_reason}")

        try:
            again = input("\nPlay again? (y/n): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nGame exited.")
            return

        if again not in ("y", "yes"):
            print("Thanks for playing!")
            return

        game.reset_game()
        print("\n--- New Quantum Game ---\n")


def run_phase5_demo(seed: int = 42) -> Dict[str, Any]:
    """Run the Phase 5 cycle-collapse demonstration and save all evidence."""
    from pathlib import Path
    import matplotlib

    matplotlib.use("Agg")

    from visualization import (
        circuit_to_text,
        save_circuit_diagram,
        save_classical_board,
        save_entanglement_graph,
        save_measurement_histogram,
    )

    log_lines: List[str] = []

    def _log(msg: str = "") -> None:
        print(msg)
        log_lines.append(msg)

    _log("=== Q-Tac-Toe Phase 5: Quantum Collapse Demonstration ===")
    _log(
        "Note: Constrained collision-free post-selection is a hybrid "
        "quantum-classical game rule, not automatic physical post-selection."
    )

    game = QuantumGame()

    # Moves 1 and 2 (no cycle yet)
    r1 = game.make_quantum_move(0, 1, seed=seed)
    _log(f"\nMove 1: X selects (0, 1) -> cycle_detected={r1['cycle_detected']}")
    r2 = game.make_quantum_move(1, 2, seed=seed)
    _log(f"Move 2: O selects (1, 2) -> cycle_detected={r2['cycle_detected']}")

    # Stage Move 3 circuit/graph snapshot right before collapse for clean evidence
    pre_qe = QuantumEngine()
    pre_ge = GraphEngine(pre_qe)
    pre_ge.apply_quantum_move("X", 0, 1)
    pre_ge.apply_quantum_move("O", 1, 2)
    pre_ge.apply_quantum_move("X", 2, 0)

    _log("\nQuantum Circuit Before Collapse (Move 1: X(0,1), Move 2: O(1,2), Move 3: X(2,0)):")
    _log(circuit_to_text(pre_qe.get_quantum_circuit(), idle_wires=False))

    # Execute 1024 shots on the 3-move circuit to visualize ancilla distribution
    sim_1024 = pre_qe.simulate_circuit(shots=1024, seed=seed)
    _log("\nAncilla measurement counts (1024 shots on pre-collapse 3-move circuit):")
    for anc_bits, cnt in sorted(sim_1024["ancilla_counts"].items()):
        a0 = QuantumEngine.get_qubit_bit(anc_bits, 0)
        a1 = QuantumEngine.get_qubit_bit(anc_bits, 1)
        a2 = QuantumEngine.get_qubit_bit(anc_bits, 2)
        c1 = 0 if a0 == "1" else 1
        c2 = 1 if a1 == "1" else 2
        c3 = 2 if a2 == "1" else 0
        valid = len({c1, c2, c3}) == 3
        tag = "VALID" if valid else "COLLISION"
        _log(f"  anc[2..0]={a2}{a1}{a0} -> M1:{c1}, M2:{c2}, M3:{c3} [{tag}]: {cnt} shots")

    # Save pre-collapse circuit, graph, and histogram
    circuit_path = save_circuit_diagram(
        pre_qe.get_quantum_circuit(),
        filename="phase5_quantum_circuit.png",
        idle_wires=False,
        title="Phase 5: Quantum Circuit Before Cycle Collapse (M1-M3)",
    )
    graph_path = save_entanglement_graph(
        pre_ge.graph,
        filename="phase5_entanglement_graph.png",
        title="Phase 5: Entanglement Graph Before Collapse (Cycle [0,1,2])",
        cycle_cells=pre_ge.get_cycle_cells(),
        cycle_moves=pre_ge.get_cycle_moves(),
        component_cells=pre_ge.get_connected_component(),
    )

    # Filter/label ancilla 3-bit outcomes concisely for the histogram
    short_counts: Dict[str, int] = {}
    for anc_bits, cnt in sim_1024["ancilla_counts"].items():
        a0 = QuantumEngine.get_qubit_bit(anc_bits, 0)
        a1 = QuantumEngine.get_qubit_bit(anc_bits, 1)
        a2 = QuantumEngine.get_qubit_bit(anc_bits, 2)
        c1 = 0 if a0 == "1" else 1
        c2 = 1 if a1 == "1" else 2
        c3 = 2 if a2 == "1" else 0
        status = "OK" if len({c1, c2, c3}) == 3 else "COL"
        label = f"{a2}{a1}{a0}\n({c1},{c2},{c3})\n[{status}]"
        short_counts[label] = short_counts.get(label, 0) + cnt

    hist_path = save_measurement_histogram(
        short_counts,
        filename="phase5_measurement_histogram.png",
        title="Phase 5: Ancilla Outcomes (1024 shots) — Valid [OK] vs Collision [COL]",
        xlabel="anc[2..0] -> Resolved (M1, M2, M3)",
    )

    # Now execute Move 3 inside QuantumGame to trigger actual automatic collapse
    r3 = game.make_quantum_move(2, 0, seed=seed)
    event = r3["collapse_event"]
    _log(f"\nMove 3: X selects (2, 0) -> cycle_detected={r3['cycle_detected']}")
    _log(_format_collapse_event(event))
    _log("\nClassical Board After Collapse:")
    _log(game.format_board())

    board_path = save_classical_board(
        game.classical_game.board,
        filename="phase5_classical_board.png",
        title="Phase 5: Classical Board After Cycle Collapse",
        winning_line=game.winning_line,
        cell_move_ids=game.cell_move_ids,
    )

    resolved_cells = [rec["cell"] for rec in event["resolved_moves"]]
    assert len(set(resolved_cells)) == 3, "Resolved cells must all be distinct!"
    assert set(resolved_cells) == {0, 1, 2}

    _log("\nSaved artifacts:")
    _log(f"  Circuit diagram:      {circuit_path}")
    _log(f"  Entanglement graph:   {graph_path}")
    _log(f"  Histogram:            {hist_path}")
    _log(f"  Classical board:      {board_path}")

    log_path = Path("screenshots") / "phase5_terminal_log.txt"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    _log(f"  Terminal log:         {log_path}")

    return {
        "collapse_event": event,
        "board": game.classical_game.get_board_state(),
        "artifacts": {
            "circuit": str(circuit_path),
            "graph": str(graph_path),
            "histogram": str(hist_path),
            "board": str(board_path),
            "log": str(log_path),
        },
    }


if __name__ == "__main__":
    import sys

    if "--demo" in sys.argv:
        run_phase5_demo()
    else:
        play_terminal()
