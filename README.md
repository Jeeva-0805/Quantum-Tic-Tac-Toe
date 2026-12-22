# Q-Tac-Toe — Quantum Tic-Tac-Toe

> **Where Strategy Meets Quantum Mechanics.**

[![Python 3.13](https://img.shields.io/badge/Python-3.13%2B-38bdf8?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Qiskit 2.6.3](https://img.shields.io/badge/Qiskit-2.6.3-a855f7?style=flat-square)](https://www.ibm.com/quantum/qiskit)
[![Streamlit 1.69.0](https://img.shields.io/badge/Streamlit-1.69.0-22d3ee?style=flat-square&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Tests 152 Passed](https://img.shields.io/badge/Pytest-152%20passed-34d399?style=flat-square)](documentation/TEST_REPORT.md)

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Streamlit%20Cloud-ff4b4b?style=flat-square&logo=streamlit&logoColor=white)](https://quantum-tic-tac-toe-7u9u7tme2mwwcwck2ucefc.streamlit.app/)

**Live Demo:** https://quantum-tic-tac-toe-7u9u7tme2mwwcwck2ucefc.streamlit.app/

---

## Project Overview

**Q-Tac-Toe** is an intermediate-level Quantum Computing internship project that brings superposition, entanglement, dependency cycles, and projective quantum measurement to life inside a playable two-player **Quantum Tic-Tac-Toe** web application powered by **Qiskit 2.x** and **Streamlit**.

> **Simulator Notice:** All quantum circuits and measurements execute on Qiskit's ideal, noise-free classical simulator (`StatevectorSampler` and `Statevector`) — **not** on physical quantum hardware.

## Problem Statement

Core quantum computing concepts—superposition, entanglement, ancilla registers, parity encoding, and measurement collapse—are often difficult to grasp purely from equations and static textbook diagrams. Beginners and intermediate learners benefit from an interactive system where every strategic action directly constructs a real quantum circuit, updates a dependency graph, and produces observable measurement outcomes.

## Objectives

1. Build a fully playable two-player game supporting both **Classical** and **Quantum** modes.
2. Construct real **Qiskit 2.x** circuits using `H`, `CNOT`, and Pauli-`X` gates with dedicated per-move **ancilla qubits**.
3. Detect both **2-edge parallel cycles** and **3+ cell cycles** using a **NetworkX `MultiGraph`**.
4. Implement **collision-free hybrid quantum-classical collapse** using `StatevectorSampler(shots=1)` with a normalized Qiskit `Statevector` fallback (never substituting Python/NumPy random).
5. Deliver a responsive, futuristic dark-theme **Streamlit dashboard** with a live circuit viewer, live entanglement graph, interactive **Quantum Lab**, real-time **Game Analytics**, and CSV/JSON export.
6. Verify every subsystem with automated **Pytest** and **Streamlit `AppTest`** suites.

## Key Features

- **Dual Game Modes:** Traditional **Classical Mode** (`TicTacToe`) and full **Quantum Mode** (`QuantumGame`) with independent state.
- **Interactive 3×3 Glowing Board:** Neon blue **X**, pink-red **O**, cyan selection highlights, emerald winning line, multiple pending marks per cell (`X1`, `O2`, `X3`), and mobile-friendly 3×3 layout.
- **Real Qiskit 2.x Circuits:** 9 `board` qubits + up to 9 `ancilla` qubits (`H → CX → X → CX → X`), live circuit inspector, and lossless active-qubit compaction (~177× faster simulation).
- **NetworkX Entanglement Graph:** Fixed 3×3 `MultiGraph` showing X (blue), O (pink-red), cycles (purple), affected branches (amber), and parallel edges drawn separately.
- **Automatic Collapse & Snapshots:** Prominent cycle-detection banner with before/after tabs (*Pre-Collapse Circuit*, *Pre-Collapse Graph*, *Post-Collapse Board*).
- **Quantum Lab:** Standalone educational sandbox covering Hadamard (`H`), 2-cell Q-Tac-Toe superposition, Bell-state entanglement (`|Φ⁺⟩`), and measurement sampling (`128`–`2048` shots).
- **Game Analytics & Export:** Real session statistics, gate usage and outcome charts, active exact statevector probabilities, collapse event log, and **CSV / JSON download**.

## Classical & Quantum Game Modes

| Aspect | Classical Mode | Quantum Mode |
| :--- | :--- | :--- |
| Marks per turn | 1 permanent mark | 2 different empty cells in superposition |
| Shared empty cells | Not allowed | Multiple pending marks allowed (`X1`, `O2`, ...) |
| Measurement | None | Triggered automatically when a dependency cycle closes |
| Ownership tracking | Board cell directly | Dedicated per-move ancilla qubit + move metadata |
| Simultaneous wins | Impossible | Resolved by earliest latest move ID (tie → draw) |
| Last empty cell | Normal move | Deterministic final classical mark |

## Quantum Computing Concepts

- **Superposition:** `H(anc)` puts each move's ancilla into `(|0⟩ + |1⟩) / √2`.
- **Entanglement & Gates:** `CX(anc, board[cell_a]) → X(anc) → CX(anc, board[cell_b]) → X(anc)` correlates `anc=1 ↔ cell_a` and `anc=0 ↔ cell_b`.
- **Ancilla Ownership vs. Parity:** Overlapping CNOT gates on a shared cell can XOR back to `|0⟩`. Dedicated ancilla qubits + move metadata preserve exact player ownership.
- **Little-Endian Bit Ordering:** Qubit `0` is the rightmost bit (`bitstring[-1]`).
- **Hybrid Collision-Free Collapse:** Bounded `StatevectorSampler(shots=1)` rejection sampling with normalized feasible-outcome `Statevector` fallback keeps one mark per cell. (Documented as a hybrid game rule, not automatic physical post-selection.)

See [documentation/QUANTUM_CONCEPTS.md](documentation/QUANTUM_CONCEPTS.md) for full mathematical derivations.

## System Architecture

```mermaid
flowchart TB
    UI["Streamlit Dashboard (app.py)\nHome • Play Game • Quantum Lab • Analytics • How to Play • About"]
    QG["QuantumGame Orchestrator (quantum_game.py)\nCollapse • Tie-Breaking • Logs • Circuit Compaction"]
    CL["Classical Engine (game_logic.py)\n3x3 Board • Rules • Win/Draw"]
    QE["Quantum Engine (quantum_engine.py)\nQiskit 2.x • H/CNOT/X • StatevectorSampler"]
    GE["Graph Engine (graph_engine.py)\nNetworkX MultiGraph • Cycle Detection"]
    VIZ["Visualization (visualization.py)\nCircuits • Graphs • Histograms • Boards"]

    UI --> CL
    UI --> QG
    UI --> VIZ
    QG --> CL
    QG --> QE
    QG --> GE
    QE --> VIZ
    GE --> VIZ
```

See [documentation/SYSTEM_ARCHITECTURE.md](documentation/SYSTEM_ARCHITECTURE.md) for details.

## Technology Stack

- **Language:** Python 3.10+ (verified on Python `3.13.5`)
- **Quantum SDK:** `qiskit==2.6.3` (`StatevectorSampler`, `Statevector`)
- **Web UI:** `streamlit==1.69.0`
- **Graph Engine:** `networkx==3.7`
- **Math & Plotting:** `numpy==2.5.5`, `matplotlib==3.11.2`, `pylatexenc==2.11`
- **Testing (dev):** `pytest==9.2.0` (`streamlit.testing.v1.AppTest`)
- **Optional Aer (dev):** `qiskit-aer==0.18.4`

## Project Folder Structure

```text
Quantum-Tic-Tac-Toe/
├── .streamlit/
│   └── config.toml                 # Dark futuristic Streamlit theme config
├── documentation/
│   ├── PROJECT_OVERVIEW.md         # Problem statement, scope & roadmap
│   ├── SYSTEM_ARCHITECTURE.md      # Module responsibilities & data flow
│   ├── QUANTUM_CONCEPTS.md         # Gate math, bit ordering & hybrid collapse
│   ├── TEST_REPORT.md              # Verified Phase 7 test & QA results
│   ├── DEPLOYMENT_GUIDE.md         # GitHub & Streamlit Community Cloud guide
│   └── USER_GUIDE.md               # Step-by-step player & Lab manual
├── screenshots/
│   ├── 01_home.png                 # Home page (live browser capture)
│   ├── 02_classical_game.png       # Classical Mode (live browser capture)
│   └── 03_... – 12_winner_screen.png
├── tests/
│   ├── test_game_logic.py          # Classical engine tests (38)
│   ├── test_quantum_engine.py      # Qiskit engine tests (40)
│   ├── test_graph_engine.py        # NetworkX cycle tests (25)
│   ├── test_quantum_game.py        # Collapse & integration tests (30)
│   └── test_app_ui.py              # Streamlit AppTest UI tests (19)
├── app.py                          # Streamlit web dashboard
├── quantum_game.py                 # Integrated QuantumGame + CLI mode/demo
├── quantum_engine.py               # Qiskit 2.x circuit & simulator engine
├── graph_engine.py                 # NetworkX MultiGraph cycle detector + demo
├── game_logic.py                   # Classical 3x3 Tic-Tac-Toe + CLI mode
├── visualization.py                # Dark & light Matplotlib renderers
├── requirements.txt                # Exact pinned runtime dependencies
├── requirements-dev.txt            # Runtime + pytest & qiskit-aer
├── .gitignore                      # Git exclusion rules
└── README.md
```

## Installation Instructions

```bash
git clone https://github.com/Jeeva-0805/Quantum-Tic-Tac-Toe.git
cd Quantum-Tic-Tac-Toe

# Create and activate virtual environment
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

# Install runtime dependencies (or requirements-dev.txt for pytest)
pip install -r requirements-dev.txt
```

## Local Execution Commands

```bash
# Launch the Streamlit web dashboard (recommended)
python -m streamlit run app.py

# Terminal Classical Tic-Tac-Toe
python game_logic.py

# Terminal Quantum Tic-Tac-Toe
python quantum_game.py

# Standalone phase demonstrations (save PNGs into screenshots/)
python quantum_engine.py
python graph_engine.py
python quantum_game.py --demo
```

## Gameplay Instructions

1. Open **Play Game** and choose **Quantum Mode** or **Classical Mode**.
2. In **Quantum Mode**, Player `X` starts by clicking **two different empty cells** and clicking **Confirm Quantum Move**.
3. Pending moves appear as `X1`, `O2`, `X3`, etc. Multiple pending marks may share a cell.
4. When moves form a **cycle**, Qiskit measures the affected connected component and collapses every move in it to permanent classical marks.
5. Three matching permanent marks in a row, column, or diagonal win. Full gameplay guidance is in [documentation/USER_GUIDE.md](documentation/USER_GUIDE.md).

## Application Screenshots

| Home Page (Live Browser) | Classical Mode (Live Browser) |
| :---: | :---: |
| ![Home](screenshots/01_home.png) | ![Classical Game](screenshots/02_classical_game.png) |

| Cycle Detection | Quantum Circuit |
| :---: | :---: |
| ![Cycle Detection](screenshots/05_cycle_detection.png) | ![Quantum Circuit](screenshots/07_quantum_circuit.png) |

| Entanglement Graph | Measurement Histogram (1,024 shots) |
| :---: | :---: |
| ![Entanglement Graph](screenshots/08_entanglement_graph.png) | ![Histogram](screenshots/10_measurement_histogram.png) |

| Quantum Collapse Result | Winner Screen |
| :---: | :---: |
| ![Collapse](screenshots/06_quantum_collapse.png) | ![Winner](screenshots/12_winner_screen.png) |

## Testing Instructions & Actual Results

```bash
python -m pytest -v
```

Verified results from [documentation/TEST_REPORT.md](documentation/TEST_REPORT.md):
- **Total tests:** `152`
- **Passed:** `152`
- **Failed:** `0`
- **Skipped:** `0`
- **Execution time:** `60.23s`
- **Code coverage:** Unavailable (`pytest-cov` / `coverage` not installed).

## Technical Limitations

- Uses Qiskit's ideal, noise-free classical simulator (`StatevectorSampler` / `Statevector`) rather than physical quantum hardware.
- Collision-free collapse post-selection is a **hybrid quantum-classical game rule**, not automatic physical post-selection.
- Wide Streamlit tables scroll horizontally inside their containers on narrow mobile screens.

## Future Enhancements

- AI opponent (minimax / quantum-heuristic strategy).
- Optional noisy `AerSimulator` backend comparing ideal vs. decohered collapse statistics.
- Online two-player rooms with shareable session codes.
- Optional IBM Quantum hardware execution for small circuits.

## External Resources & References

- [Qiskit Documentation (IBM Quantum)](https://docs.quantum.ibm.com/)
- [Streamlit Documentation](https://docs.streamlit.io/)
- [NetworkX Documentation](https://networkx.org/documentation/stable/)
- Allan Goff, *Quantum Tic-Tac-Toe: A Teaching Metaphor for Superposition in Quantum Mechanics* (American Journal of Physics, 2006)

## AI Assistance Acknowledgement

Architecture scaffolding, modular implementation, debugging, automated test authoring, UI refinement, and documentation were developed collaboratively with **Antigravity (Google DeepMind)** and verified through automated Pytest runs (`152/152` passing) and live browser QA.
