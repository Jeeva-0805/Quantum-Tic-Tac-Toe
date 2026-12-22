# Quantum Computing Concepts — Q-Tac-Toe

## 1. Register Architecture
Every active circuit uses 18 named qubits:
- **`board[0..8]`** (9 qubits): Represents cells `0` through `8` of the 3×3 board.
- **`ancilla[0..8]`** (9 qubits): Dedicated control qubit for each pending quantum move.
- **`c_board[0..8]`** and **`c_ancilla[0..8]`**: Matching classical registers used exclusively on measurement copies.

## 2. Gate Sequence for a Superposition Move
For a move placing player $P \in \{X, O\}$ across cells $a$ and $b$ using ancilla $q$:

1. Initial state:
   $$|0\rangle_q |0\rangle_a |0\rangle_b$$
2. **Hadamard `H(q)`:**
   $$\frac{|0\rangle_q + |1\rangle_q}{\sqrt{2}} |0\rangle_a |0\rangle_b$$
3. **CNOT `CX(q, board[a])`:**
   $$\frac{|0\rangle_q |0\rangle_a |0\rangle_b + |1\rangle_q |1\rangle_a |0\rangle_b}{\sqrt{2}}$$
4. **Pauli-X `X(q)`:**
   $$\frac{|1\rangle_q |0\rangle_a |0\rangle_b + |0\rangle_q |1\rangle_a |0\rangle_b}{\sqrt{2}}$$
5. **CNOT `CX(q, board[b])`:**
   $$\frac{|1\rangle_q |0\rangle_a |1\rangle_b + |0\rangle_q |1\rangle_a |0\rangle_b}{\sqrt{2}}$$
6. **Pauli-X `X(q)` (restore orientation):**
   $$\frac{|0\rangle_q |0\rangle_a |1\rangle_b + |1\rangle_q |1\rangle_a |0\rangle_b}{\sqrt{2}}$$

**Resulting encoding:**
- Measuring ancilla $q = 1$ selects **`cell_a`**.
- Measuring ancilla $q = 0$ selects **`cell_b`**.

## 3. Why Ancilla Qubits Are Essential (Parity Cancellation)
Consider two overlapping moves: `X(0, 4)` on `ancilla[0]` and `O(4, 8)` on `ancilla[1]`. Both CNOT gates target `board[4]`. On the branch where `anc[0]=0` (X chooses `4`) and `anc[1]=1` (O chooses `4`), the two CNOTs XOR `board[4]` back to $|0\rangle$ (`1 ⊕ 1 = 0`).

Therefore, board-qubit measurements alone cannot distinguish empty cells from even-parity collisions. Tracking individual **ancilla measurement outcomes** alongside move metadata guarantees exact player ownership.

## 4. Qiskit Little-Endian Bit Ordering
Qiskit orders bitstrings from highest index (left) to lowest index (right):
- Qubit `0` is at index `-1` (`bitstring[-1]`).
- Qubit `k` is at index `-(k + 1)`.
- Full 18-bit `Statevector` strings follow `<ancilla[8..0]><board[8..0]>`.

## 5. Logical Dependency Graph vs. Physical Entanglement
`GraphEngine` builds an undirected NetworkX `MultiGraph` connecting the two endpoints of each pending move. Cycles identify moves that constrain one another when collapsing onto single classical cells.

> **Important Distinction:** The dependency graph tracks *logical move dependencies* for collapse scheduling; it does **not** independently prove physical multipartite quantum entanglement.

## 6. Hybrid Quantum-Classical Collapse Rule
In an ideal 3-move cycle (`X(0,1)`, `O(1,2)`, `X(2,0)`), the 3 ancillas have 8 equally likely bitstrings (`1/8 = 12.5%` each), but only **2** (`000` and `111`) assign all 3 moves to distinct cells.

To guarantee playable single-mark-per-cell outcomes:
1. Enumerate all feasible collision-free assignments avoiding occupied classical cells.
2. Execute bounded single-shot rejection sampling using Qiskit `StatevectorSampler(shots=1)` (default `max_attempts = 32`).
3. If rejection sampling reaches `max_attempts`, initialize a normalized Qiskit `Statevector` circuit over the feasible outcomes with probabilities proportional to their original quantum probabilities, and draw 1 shot with `StatevectorSampler`.
4. If zero feasible assignments exist, raise `CollapseResolutionError` without mutating the board.

> **Scientific Accuracy Note:** Constrained collision-free post-selection is a **hybrid quantum-classical game rule**, not a claim that collision-free post-selection occurs automatically in physical quantum mechanics.

## 7. Simulated vs. Physical Quantum Hardware
All experiments and gameplay collapses use Qiskit's classical `StatevectorSampler` and `Statevector` simulator, which computes Born-rule probabilities ($p_i = |\alpha_i|^2$) analytically and draws shots via classical PRNG. Real superconducting/trapped-ion/photonic hardware additionally exhibits gate error, readout error, connectivity limits, and decoherence.
