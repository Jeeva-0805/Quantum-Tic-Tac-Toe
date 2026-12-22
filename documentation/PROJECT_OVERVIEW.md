# Project Overview — Q-Tac-Toe

## Identification
- **Project Name:** Q-Tac-Toe — Quantum Tic-Tac-Toe
- **Category:** Quantum Computing
- **Difficulty Level:** Intermediate
- **Primary Stack:** Python 3.13, Qiskit SDK 2.6.3, Streamlit 1.69.0, NetworkX 3.7, NumPy 2.5.5, Matplotlib 3.11.2

## Problem Statement
Quantum mechanics concepts such as superposition, entanglement, ancilla registers, and projective measurement are abstract when taught exclusively with linear algebra and static diagrams. Learners often struggle to connect quantum gates (`H`, `CNOT`, `X`) to tangible state transitions and measurement distributions.

## Solution
Q-Tac-Toe wraps a real Qiskit 2.x circuit simulator inside an intuitive two-player game. Every move constructs actual quantum gates on dedicated ancilla qubits, updates a NetworkX logical dependency graph, and triggers genuine `StatevectorSampler` measurement collapse when cycles close. An independent **Quantum Lab** lets learners explore single- and two-qubit experiments without leaving the app.

## Project Objectives
1. Deliver playable **Classical** and **Quantum** 3×3 Tic-Tac-Toe modes.
2. Demonstrate real Qiskit 2.x circuits (`QuantumRegister`, `ClassicalRegister`, `Statevector`, `StatevectorSampler`) with zero classical RNG substitution.
3. Preserve exact player ownership across overlapping moves using per-move ancilla qubits rather than board-qubit parity alone.
4. Detect both 2-edge parallel cycles and 3+ cell cycles using NetworkX.
5. Resolve collisions deterministically/fairly via a clearly documented hybrid quantum-classical collapse rule.
6. Provide a responsive dark-theme Streamlit web UI, analytics, and downloadable move history (CSV/JSON).
7. Maintain strong automated test coverage (`152/152` tests passing across engine and UI suites).

## Development Phases Completed
- **Phase 1:** Environment setup, dependency verification, modular scaffold, Hadamard simulator check.
- **Phase 2:** Classical `TicTacToe` engine (`game_logic.py`), CLI runner, 38 pytest tests.
- **Phase 3:** Qiskit 2.x `QuantumEngine` (`quantum_engine.py`), visualization utilities (`visualization.py`), 40 pytest tests.
- **Phase 4:** NetworkX `MultiGraph` `GraphEngine` (`graph_engine.py`), parallel + standard cycle detection, 5-scenario demo, 25 pytest tests.
- **Phase 5:** Integrated `QuantumGame` (`quantum_game.py`), hybrid collision-free collapse, circuit compaction, simultaneous win tie-break, 30 pytest tests.
- **Phase 6:** Futuristic dark-theme Streamlit dashboard (`app.py`), Quantum Lab, Game Analytics, CSV/JSON export, 19 `AppTest` tests.
- **Phase 7:** Code audit, ~177× faster exact active-qubit simulation compaction, UI polish, 152/152 passing tests, 12 submission screenshots, `TEST_REPORT.md`.
- **Phase 8:** Streamlit theme config, pinned dependency files, complete documentation suite, Git initialization, GitHub & Streamlit Community Cloud deployment readiness.

## Scope Disclaimer
All quantum measurements are simulated on ideal classical CPU hardware using Qiskit's `StatevectorSampler` and `Statevector` APIs. The application does not execute on physical quantum processors.
