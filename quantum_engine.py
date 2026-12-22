"""Quantum circuit engine for Q-Tac-Toe using Qiskit SDK 2.x APIs.

Phase 3 implements:
- Named 9-qubit board register, 9-qubit ancilla register, and matching classical registers.
- Superposition moves via H -> CNOT(anc, a) -> X(anc) -> CNOT(anc, b) -> X(anc).
- Per-move metadata tracking (owner, cells, ancilla, status, resolved cell).
- Exact statevector probabilities and StatevectorSampler simulations on circuit copies.
- Single-shot move measurement using Qiskit (no Python/NumPy RNG substitution).
- Runnable demonstration script under ``__main__``.

Note: Full entanglement cycle detection, multi-move collision resolution, and
the Streamlit UI are intentionally deferred to later phases.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Dict, List, Optional, Tuple

from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit.primitives import StatevectorSampler
from qiskit.quantum_info import Statevector


@dataclass
class QuantumMove:
    """Metadata record for a single quantum superposition move."""

    move_id: int
    player: str
    cell_a: int
    cell_b: int
    ancilla_qubit: int
    status: str = "pending"
    resolved_cell: Optional[int] = None
    measured_ancilla_bit: Optional[str] = None


class QuantumEngine:
    """Qiskit 2.x quantum circuit manager for Q-Tac-Toe."""

    BOARD_QUBITS: int = 9
    MAX_ANCILLA_QUBITS: int = 9
    VALID_PLAYERS: Tuple[str, str] = ("X", "O")

    def __init__(
        self,
        num_board_qubits: int = BOARD_QUBITS,
        max_ancilla_qubits: int = MAX_ANCILLA_QUBITS,
    ) -> None:
        if num_board_qubits != self.BOARD_QUBITS:
            raise ValueError(f"Q-Tac-Toe requires exactly {self.BOARD_QUBITS} board qubits.")
        if isinstance(max_ancilla_qubits, bool) or not isinstance(max_ancilla_qubits, int):
            raise ValueError("max_ancilla_qubits must be a positive integer.")
        if not (1 <= max_ancilla_qubits <= self.MAX_ANCILLA_QUBITS):
            raise ValueError(
                f"max_ancilla_qubits must be between 1 and {self.MAX_ANCILLA_QUBITS}."
            )

        self.num_board_qubits: int = num_board_qubits
        self.max_ancilla_qubits: int = max_ancilla_qubits

        self.board_qr: QuantumRegister
        self.ancilla_qr: QuantumRegister
        self.board_cr: ClassicalRegister
        self.ancilla_cr: ClassicalRegister
        self.circuit: QuantumCircuit

        self._move_history: List[QuantumMove] = []
        self._next_ancilla: int = 0
        self._next_move_id: int = 1

        self.initialize_circuit()

    def initialize_circuit(self) -> QuantumCircuit:
        """Create a fresh quantum circuit with board, ancilla, and classical registers."""
        self.board_qr = QuantumRegister(self.num_board_qubits, name="board")
        self.ancilla_qr = QuantumRegister(self.max_ancilla_qubits, name="ancilla")
        self.board_cr = ClassicalRegister(self.num_board_qubits, name="c_board")
        self.ancilla_cr = ClassicalRegister(self.max_ancilla_qubits, name="c_ancilla")

        self.circuit = QuantumCircuit(
            self.board_qr,
            self.ancilla_qr,
            self.board_cr,
            self.ancilla_cr,
            name="Q-Tac-Toe",
        )
        return self.circuit

    def reset_circuit(self) -> None:
        """Reset the quantum circuit, ancilla allocation pointer, and move history."""
        self._move_history = []
        self._next_ancilla = 0
        self._next_move_id = 1
        self.initialize_circuit()

    @staticmethod
    def _validate_cell_index(cell_index: Any, label: str) -> None:
        if isinstance(cell_index, bool) or not isinstance(cell_index, int):
            raise ValueError(f"{label} must be an integer between 0 and 8.")
        if not (0 <= cell_index < QuantumEngine.BOARD_QUBITS):
            raise ValueError(f"{label} ({cell_index}) is out of range (0-8).")

    def _validate_quantum_move(self, player: str, cell_a: int, cell_b: int) -> None:
        if player not in self.VALID_PLAYERS:
            raise ValueError(f"Invalid player '{player}'. Expected 'X' or 'O'.")
        self._validate_cell_index(cell_a, "cell_a")
        self._validate_cell_index(cell_b, "cell_b")
        if cell_a == cell_b:
            raise ValueError("Quantum move cells must be different (cell_a != cell_b).")
        if self._next_ancilla >= self.max_ancilla_qubits:
            raise RuntimeError(
                f"No ancilla qubits available (capacity {self.max_ancilla_qubits} reached)."
            )

    def apply_quantum_move(
        self,
        player: str,
        cell_a: int,
        cell_b: int,
        move_id: Optional[int] = None,
    ) -> QuantumMove:
        """Apply a two-cell superposition move using a dedicated ancilla qubit.

        Gate sequence on allocated ancilla ``anc``:
            1. H(anc)                  -> equal superposition (|0> + |1>) / sqrt(2)
            2. CX(anc, board[cell_a])  -> excite cell_a when ancilla is |1>
            3. X(anc)                  -> flip ancilla orientation
            4. CX(anc, board[cell_b])  -> excite cell_b when original ancilla was |0>
            5. X(anc)                  -> restore ancilla so |1> <-> cell_a, |0> <-> cell_b

        If ``move_id`` is provided (e.g., when rebuilding an active circuit with
        global game move IDs), that unique ID is used instead of the internal
        auto-increment counter.

        Returns the tracked ``QuantumMove`` metadata record.
        """
        self._validate_quantum_move(player, cell_a, cell_b)

        anc_idx = self._next_ancilla
        if move_id is None:
            assigned_move_id = self._next_move_id
            self._next_move_id += 1
        else:
            if isinstance(move_id, bool) or not isinstance(move_id, int):
                raise ValueError("move_id must be an integer.")
            if any(m.move_id == move_id for m in self._move_history):
                raise ValueError(f"Duplicate move_id {move_id} in QuantumEngine.")
            assigned_move_id = move_id
            if move_id >= self._next_move_id:
                self._next_move_id = move_id + 1

        anc = self.ancilla_qr[anc_idx]

        self.circuit.h(anc)
        self.circuit.cx(anc, self.board_qr[cell_a])
        self.circuit.x(anc)
        self.circuit.cx(anc, self.board_qr[cell_b])
        self.circuit.x(anc)
        self.circuit.barrier(label=f"M{assigned_move_id}:{player}({cell_a},{cell_b})")

        move = QuantumMove(
            move_id=assigned_move_id,
            player=player,
            cell_a=cell_a,
            cell_b=cell_b,
            ancilla_qubit=anc_idx,
            status="pending",
            resolved_cell=None,
            measured_ancilla_bit=None,
        )
        self._move_history.append(move)
        self._next_ancilla += 1
        return replace(move)

    def get_quantum_circuit(self, copy: bool = True) -> QuantumCircuit:
        """Return the active quantum circuit (a defensive copy by default)."""
        return self.circuit.copy() if copy else self.circuit

    def get_move_history(self) -> List[QuantumMove]:
        """Return copies of all recorded quantum moves in chronological order."""
        return [replace(move) for move in self._move_history]

    def get_move_by_id(self, move_id: int) -> QuantumMove:
        """Return a copy of the move metadata matching ``move_id``."""
        for move in self._move_history:
            if move.move_id == move_id:
                return replace(move)
        raise KeyError(f"Quantum move with move_id={move_id} not found.")

    def get_available_ancillas(self) -> int:
        """Return the number of unused ancilla qubits remaining."""
        return self.max_ancilla_qubits - self._next_ancilla

    # ------------------------------------------------------------------
    # Bit-ordering helpers (Qiskit uses little-endian ordering)
    # ------------------------------------------------------------------

    @staticmethod
    def get_qubit_bit(bitstring: str, qubit_index: int) -> str:
        """Extract the bit for ``qubit_index`` from a Qiskit little-endian bitstring.

        In Qiskit, qubit 0 is the rightmost character (``bitstring[-1]``), and
        qubit ``k`` is at ``bitstring[-(k + 1)]``.
        """
        if isinstance(qubit_index, bool) or not isinstance(qubit_index, int):
            raise ValueError("qubit_index must be an integer.")
        if not (0 <= qubit_index < len(bitstring)):
            raise ValueError(
                f"qubit_index {qubit_index} out of range for bitstring of length {len(bitstring)}."
            )
        return bitstring[-(qubit_index + 1)]

    @staticmethod
    def get_active_cells_from_bitstring(board_bitstring: str) -> List[int]:
        """Return sorted board cell indices whose bit equals ``'1'``."""
        return [
            idx
            for idx in range(len(board_bitstring))
            if QuantumEngine.get_qubit_bit(board_bitstring, idx) == "1"
        ]

    def split_full_bitstring(self, full_bitstring: str) -> Tuple[str, str]:
        """Split a full circuit bitstring into ``(board_bits, ancilla_bits)``.

        Because the circuit registers are ordered ``(board, ancilla)``, Qiskit
        formats full-state bitstrings as ``<ancilla_bits><board_bits>``.
        """
        expected_len = self.num_board_qubits + self.max_ancilla_qubits
        if len(full_bitstring) != expected_len:
            raise ValueError(
                f"Expected bitstring of length {expected_len}, got {len(full_bitstring)}."
            )
        ancilla_bits = full_bitstring[: self.max_ancilla_qubits]
        board_bits = full_bitstring[self.max_ancilla_qubits :]
        return board_bits, ancilla_bits

    # ------------------------------------------------------------------
    # Exact statevector & StatevectorSampler simulation
    # ------------------------------------------------------------------

    def get_statevector(self) -> Statevector:
        """Compute the exact ``Statevector`` of the active measurement-free circuit."""
        return Statevector.from_instruction(self.circuit)

    def get_probabilities(
        self,
        target: str = "all",
        decimals: int = 8,
        include_zeros: bool = False,
    ) -> Dict[str, float]:
        """Calculate exact statevector probabilities without altering the active circuit.

        Parameters
        ----------
        target:
            - ``"all"``: full 18-bit ``<ancilla><board>`` basis states.
            - ``"board"``: marginal probabilities over the 9 board qubits.
            - ``"ancilla"``: marginal probabilities over the ancilla register.
        decimals:
            Decimal precision passed to Qiskit's probability computation.
        include_zeros:
            If ``False`` (default), omit states with probability rounded to zero.
        """
        sv = self.get_statevector()
        if target == "all":
            raw_probs = sv.probabilities_dict(decimals=decimals)
        elif target == "board":
            qargs = list(range(self.num_board_qubits))
            raw_probs = sv.probabilities_dict(qargs=qargs, decimals=decimals)
        elif target == "ancilla":
            qargs = list(
                range(self.num_board_qubits, self.num_board_qubits + self.max_ancilla_qubits)
            )
            raw_probs = sv.probabilities_dict(qargs=qargs, decimals=decimals)
        else:
            raise ValueError("target must be one of 'all', 'board', or 'ancilla'.")

        cleaned: Dict[str, float] = {}
        for bitstring, prob in raw_probs.items():
            prob_float = float(prob)
            if include_zeros or prob_float > 0.0:
                cleaned[str(bitstring)] = prob_float
        return cleaned

    def _build_measurement_copy(self) -> QuantumCircuit:
        """Return a diagnostic copy of the active circuit with all registers measured."""
        qc_measure = self.circuit.copy()
        qc_measure.measure(self.board_qr, self.board_cr)
        qc_measure.measure(self.ancilla_qr, self.ancilla_cr)
        return qc_measure

    def _build_compact_measurement_circuit(
        self,
    ) -> Tuple[QuantumCircuit, List[int], List[int]]:
        """Build an exact sub-circuit over only active (non-idle) qubits.

        Idle qubits remain strictly in |0> because no gates act on them, so
        sampling the active-qubit sub-circuit with Qiskit ``StatevectorSampler``
        and padding idle bits with ``'0'`` yields the exact same joint quantum
        probability distribution while avoiding exponential overhead.
        """
        active_board_set = set()
        active_anc_set = set()
        for inst in self.circuit.data:
            if inst.operation.name == "barrier":
                continue
            for q in inst.qubits:
                reg_info = self.circuit.find_bit(q).registers
                for reg, reg_idx in reg_info:
                    if reg == self.board_qr:
                        active_board_set.add(int(reg_idx))
                    elif reg == self.ancilla_qr:
                        active_anc_set.add(int(reg_idx))

        active_board = sorted(active_board_set)
        active_anc = sorted(active_anc_set)

        if not active_board and not active_anc:
            empty_qc = QuantumCircuit(1, 1, name="EmptyMeasure")
            empty_qc.measure(0, 0)
            return empty_qc, [], []

        total_active = len(active_board) + len(active_anc)
        qc_compact = QuantumCircuit(name="CompactMeasure")
        c_board_compact = ClassicalRegister(len(active_board), name="cb") if active_board else None
        c_anc_compact = ClassicalRegister(len(active_anc), name="ca") if active_anc else None
        q_compact = QuantumRegister(total_active, name="q")
        qc_compact.add_register(q_compact)
        if c_board_compact is not None:
            qc_compact.add_register(c_board_compact)
        if c_anc_compact is not None:
            qc_compact.add_register(c_anc_compact)

        qubit_map: Dict[Any, Any] = {}
        for pos, b_idx in enumerate(active_board):
            qubit_map[self.board_qr[b_idx]] = q_compact[pos]
        offset = len(active_board)
        for pos, a_idx in enumerate(active_anc):
            qubit_map[self.ancilla_qr[a_idx]] = q_compact[offset + pos]

        for inst in self.circuit.data:
            if inst.operation.name == "barrier":
                continue
            mapped_qubits = [qubit_map[q] for q in inst.qubits]
            qc_compact.append(inst.operation, mapped_qubits)

        for pos in range(len(active_board)):
            qc_compact.measure(q_compact[pos], c_board_compact[pos])
        for pos in range(len(active_anc)):
            qc_compact.measure(q_compact[offset + pos], c_anc_compact[pos])

        return qc_compact, active_board, active_anc

    def simulate_circuit(
        self,
        shots: int = 1024,
        seed: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Execute the active circuit using Qiskit ``StatevectorSampler``.

        Optimizes execution losslessly by sampling only non-idle qubits on a
        derived measurement copy and reconstructing full little-endian 9-bit
        ``board`` and ``ancilla`` strings (idle qubits are guaranteed ``'0'``).
        The active game circuit is never modified.
        """
        if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
            raise ValueError("shots must be a positive integer.")

        compact_qc, active_board, active_anc = self._build_compact_measurement_circuit()
        sampler = StatevectorSampler(seed=seed)
        job = sampler.run([compact_qc], shots=shots)
        pub_result = job.result()[0]

        zero_board = "0" * self.num_board_qubits
        zero_anc = "0" * self.max_ancilla_qubits

        if not active_board and not active_anc:
            board_bitstrings = [zero_board] * shots
            ancilla_bitstrings = [zero_anc] * shots
        else:
            raw_board = (
                [str(b) for b in pub_result.data.cb.get_bitstrings()]
                if active_board
                else [""] * shots
            )
            raw_anc = (
                [str(a) for a in pub_result.data.ca.get_bitstrings()]
                if active_anc
                else [""] * shots
            )
            board_bitstrings = []
            ancilla_bitstrings = []
            for rb, ra in zip(raw_board, raw_anc):
                b_arr = ["0"] * self.num_board_qubits
                for pos, full_idx in enumerate(active_board):
                    b_arr[self.num_board_qubits - 1 - full_idx] = rb[len(active_board) - 1 - pos]
                a_arr = ["0"] * self.max_ancilla_qubits
                for pos, full_idx in enumerate(active_anc):
                    a_arr[self.max_ancilla_qubits - 1 - full_idx] = ra[len(active_anc) - 1 - pos]
                board_bitstrings.append("".join(b_arr))
                ancilla_bitstrings.append("".join(a_arr))

        combined_bitstrings = [
            f"{a_bits} {b_bits}"
            for a_bits, b_bits in zip(ancilla_bitstrings, board_bitstrings)
        ]

        board_counts: Dict[str, int] = {}
        ancilla_counts: Dict[str, int] = {}
        combined_counts: Dict[str, int] = {}
        for b_bits, a_bits, combined in zip(
            board_bitstrings, ancilla_bitstrings, combined_bitstrings
        ):
            board_counts[b_bits] = board_counts.get(b_bits, 0) + 1
            ancilla_counts[a_bits] = ancilla_counts.get(a_bits, 0) + 1
            combined_counts[combined] = combined_counts.get(combined, 0) + 1

        return {
            "shots": shots,
            "seed": seed,
            "board_bitstrings": board_bitstrings,
            "ancilla_bitstrings": ancilla_bitstrings,
            "combined_bitstrings": combined_bitstrings,
            "board_counts": board_counts,
            "ancilla_counts": ancilla_counts,
            "counts": combined_counts,
        }

    def measure_move(
        self,
        move_id: int,
        seed: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Perform a single-shot quantum measurement to resolve one pending move.

        Uses ``StatevectorSampler(shots=1)`` on a copy of the circuit so that the
        active circuit remains untouched. The ancilla qubit associated with
        ``move_id`` determines which cell is selected:
            - ancilla bit ``'1'`` -> ``cell_a``
            - ancilla bit ``'0'`` -> ``cell_b``
        """
        target_move: Optional[QuantumMove] = None
        for move in self._move_history:
            if move.move_id == move_id:
                target_move = move
                break

        if target_move is None:
            raise KeyError(f"Quantum move with move_id={move_id} not found.")

        sim_result = self.simulate_circuit(shots=1, seed=seed)
        board_bits = sim_result["board_bitstrings"][0]
        ancilla_bits = sim_result["ancilla_bitstrings"][0]
        combined_bits = sim_result["combined_bitstrings"][0]

        ancilla_bit = self.get_qubit_bit(ancilla_bits, target_move.ancilla_qubit)
        resolved_cell = target_move.cell_a if ancilla_bit == "1" else target_move.cell_b

        target_move.status = "collapsed"
        target_move.resolved_cell = resolved_cell
        target_move.measured_ancilla_bit = ancilla_bit

        return {
            "move_id": target_move.move_id,
            "player": target_move.player,
            "cell_a": target_move.cell_a,
            "cell_b": target_move.cell_b,
            "ancilla_qubit": target_move.ancilla_qubit,
            "ancilla_bit": ancilla_bit,
            "resolved_cell": resolved_cell,
            "status": target_move.status,
            "board_bitstring": board_bits,
            "ancilla_bitstring": ancilla_bits,
            "combined_bitstring": combined_bits,
        }

    def draw_circuit(
        self,
        output: str = "text",
        idle_wires: bool = False,
        **kwargs: Any,
    ) -> Any:
        """Render the active quantum circuit as text or a Matplotlib figure."""
        if output == "text":
            return str(self.circuit.draw(output="text", idle_wires=idle_wires, **kwargs))
        if output == "mpl":
            return self.circuit.draw(output="mpl", idle_wires=idle_wires, **kwargs)
        return self.circuit.draw(output=output, idle_wires=idle_wires, **kwargs)


def run_phase3_demo(shots: int = 1024, seed: int = 42) -> Dict[str, Any]:
    """Run the Phase 3 quantum engine demonstration and save output figures."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from visualization import (
        circuit_to_text,
        save_circuit_diagram,
        save_measurement_histogram,
        save_probability_distribution,
    )

    print("=== Q-Tac-Toe Phase 3: Quantum Engine Demonstration ===")
    engine = QuantumEngine()
    move = engine.apply_quantum_move("X", 0, 4)

    print(f"\nApplied move: {move}")
    print("\nQuantum Circuit (active wires):")
    print(circuit_to_text(engine.get_quantum_circuit(), idle_wires=False))

    probs_all = engine.get_probabilities(target="all", decimals=6)
    probs_board = engine.get_probabilities(target="board", decimals=6)
    print("\nTheoretical Statevector Probabilities (full <ancilla><board>):")
    for state, prob in sorted(probs_all.items()):
        board_bits, anc_bits = engine.split_full_bitstring(state)
        active = engine.get_active_cells_from_bitstring(board_bits)
        anc_bit = engine.get_qubit_bit(anc_bits, move.ancilla_qubit)
        print(
            f"  |{state}>  (anc[{move.ancilla_qubit}]={anc_bit}, active board cells={active}) "
            f": {prob:.4f}"
        )

    print(f"\nExecuting {shots} shots with StatevectorSampler (seed={seed})...")
    sim = engine.simulate_circuit(shots=shots, seed=seed)
    print("Measured board counts:")
    for board_bits, count in sorted(sim["board_counts"].items()):
        active = engine.get_active_cells_from_bitstring(board_bits)
        pct = 100.0 * count / shots
        print(f"  board={board_bits} (cells {active}): {count} shots ({pct:.2f}%)")

    print("Measured ancilla counts:")
    for anc_bits, count in sorted(sim["ancilla_counts"].items()):
        anc_bit = engine.get_qubit_bit(anc_bits, move.ancilla_qubit)
        pct = 100.0 * count / shots
        print(f"  ancilla={anc_bits} (anc[{move.ancilla_qubit}]={anc_bit}): {count} shots ({pct:.2f}%)")

    circuit_path = save_circuit_diagram(
        engine.get_quantum_circuit(),
        filename="phase3_quantum_circuit.png",
        idle_wires=False,
        title="Q-Tac-Toe: Player X Quantum Move (Cells 0 & 4)",
    )
    hist_path = save_measurement_histogram(
        sim["board_counts"],
        filename="phase3_measurement_histogram.png",
        title=f"StatevectorSampler Board Counts ({shots} shots) — Move X(0, 4)",
        label_formatter=lambda b: f"cell {engine.get_active_cells_from_bitstring(b)}\n({b})",
    )
    prob_path = save_probability_distribution(
        probs_board,
        filename="phase3_probability_distribution.png",
        title="Theoretical Statevector Board Probabilities — Move X(0, 4)",
        label_formatter=lambda b: f"cell {engine.get_active_cells_from_bitstring(b)}\n({b})",
    )
    plt.close("all")

    print("\nSaved artifacts:")
    print(f"  Circuit diagram:          {circuit_path}")
    print(f"  Measurement histogram:    {hist_path}")
    print(f"  Probability distribution: {prob_path}")

    return {
        "move": move,
        "probabilities": probs_all,
        "simulation": sim,
        "artifacts": {
            "circuit": str(circuit_path),
            "histogram": str(hist_path),
            "probabilities": str(prob_path),
        },
    }


if __name__ == "__main__":
    run_phase3_demo()
