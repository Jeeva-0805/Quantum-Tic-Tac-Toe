# Q-Tac-Toe — Phase 7 Test & Verification Report

**Project:** Q-Tac-Toe — Quantum Tic-Tac-Toe  
**Date:** 2026-12-22  
**Environment:** Windows, Python 3.13.5, Qiskit 2.6.3, Qiskit Aer 0.18.4, Streamlit 1.69.0, NetworkX 3.7, NumPy 2.5.5, Matplotlib 3.11.2, `pylatexenc` 2.11, Pytest 9.2.0

---

## 1. Automated Test Summary

Executed with `.\.venv\Scripts\python.exe -m pytest -v`:

| Metric | Value |
| :--- | :--- |
| **Total tests** | **152** |
| **Passed** | **152** |
| **Failed** | **0** |
| **Skipped** | **0** |
| **Execution time** | **60.23s** (`0:01:00`) |
| **Code coverage** | Unavailable (`pytest-cov` / `coverage` not installed in `.venv`) |

### Suite Breakdown

| Test File | Tests | Scope |
| :--- | :---: | :--- |
| `tests/test_game_logic.py` | 38 | Classical 3×3 board, move validation, player switching, all 8 win lines for X & O, draw, reset, terminal runner |
| `tests/test_quantum_engine.py` | 40 | Register initialization, `H`/`CNOT`/`X` superposition, little-endian bit ordering, parity behavior, 1,024-shot `StatevectorSampler`, single-shot measurement, ancilla capacity, visualization helpers |
| `tests/test_graph_engine.py` | 25 | `MultiGraph` nodes/edges, metadata preservation, parallel 2-edge & standard 3+ cycle detection, no false cycles, independent components, connected branches, edge removal, `QuantumEngine` integration |
| `tests/test_quantum_game.py` | 30 | Quantum move validation, standard & parallel cycle collapses, connected branch resolution, independent component preservation, rejection-sampling fallback, impossible assignment guard, atomic board updates, simultaneous winner tie-breaking, final single-cell rule, full game loop, both feasible outcomes of mandatory 3-move cycle, compact simulation edge cases |
| `tests/test_app_ui.py` | 19 | Streamlit startup, navigation across all 6 pages, Home CTAs, Classical win/draw/restart, Quantum selection/collapse/persistence/export, all 4 Quantum Lab experiments, multi-session isolation, rerun idempotency, mode independence, 3rd-cell warning |

---

## 2. Mandatory Quantum Collapse Demonstration

Move sequence (0-based cell indices):
1. **Player X:** cells `(0, 1)` → no cycle (`X1` pending on 0, 1)
2. **Player O:** cells `(1, 2)` → no cycle (`X1`, `O2` share cell 1)
3. **Player X:** cells `(2, 0)` → **standard cycle `[0, 1, 2]` detected**, automatic Qiskit `StatevectorSampler` collapse triggered

Both mathematically feasible collision-free outcomes were verified using real Qiskit `StatevectorSampler`:

| Outcome Bitstring (`anc[2..0]`) | Qiskit Seed | Move 1 (X) | Move 2 (O) | Move 3 (X) |
| :--- | :---: | :---: | :---: | :---: |
| `000` | `seed=0` | cell `1` | cell `2` | cell `0` |
| `111` | `seed=4` | cell `0` | cell `1` | cell `2` |

Live browser test confirmed outcome `111` (`X M1 • [0]`, `O M2 • [1]`, `X M3 • [2]`) with `rejection_sampling`, `0` rejected attempts on that run, and updated graph/collapse history/analytics.

---

## 3. Bugs & Issues Identified and Fixed (Phase 7)

| Issue | Location | Fix Applied |
| :--- | :--- | :--- |
| Unused imports (`plt`, `save_entanglement_graph`, `TicTacToe`) | `app.py`, `tests/test_graph_engine.py`, `tests/test_quantum_game.py` | Removed unused imports |
| Unused local `win_set` variables | `app.py` | Removed unused variables |
| Slow 18-qubit simulation on sparse active circuits | `quantum_engine.py` | Implemented exact `_build_compact_measurement_circuit()` over non-idle qubits only (lossless padding of idle bits to `'0'`), preserving the full 18-qubit active circuit |
| Top heading/hero tight against Streamlit header bar | `app.py` | Increased `.block-container` `padding-top` from `1.4rem` to `3.6rem` |
| Uneven feature-card and metric-tile heights | `app.py` | Added `min-height` + flex alignment on `.qt-card` and `.qt-metric` |
| `⚛️ Run Simulation` button truncated at 1280px | `app.py` | Widened Quantum Lab button column ratio from `1.0` to `1.3` |
| Raw markdown backticks in Quantum Lab explanation cards | `app.py` | Replaced backticks with proper HTML `<code>` tags |
| Pluralization typo (`"1 pending moves"`) | `app.py` | Fixed to `"1 pending move"` / `"N pending moves"` |

---

## 4. Performance Observations

- **3-move 1,024-shot `StatevectorSampler` execution:** Reduced from **~2.94 s** (full 18-qubit vector, 262,144 amplitudes) to **0.0166 s** (6 active qubits, 64 amplitudes) — **~177× speedup** with mathematically identical distributions.
- **Full automated Pytest suite:** Reduced from **213.63 s** (145 tests, 1 timeout) to **60.23 s** (152 tests, 0 failures, 0 timeouts).
- **Live Streamlit browser timings (1280×800):**
  - Quantum Move 1 (`X(0,1)`): `760 ms` end-to-end
  - Quantum Move 2 (`O(1,2)`): `1,293 ms` end-to-end
  - Quantum Move 3 (`X(2,0)` + cycle collapse + snapshots): `1,610 ms` end-to-end
- **Memory hygiene:** All Matplotlib figures rendered via `figure_to_png_bytes(..., close=True)` so figures close immediately after PNG encoding.

---

## 5. Browser Verification Summary

Verified on `http://localhost:8501` across desktop (`1280×800`) and mobile (`390×844`) viewports:
- **Home:** PASS (branding, tagline, 3 CTAs, 3 feature cards, 9 tech stack pills)
- **Play Game — Classical Mode & Winner Screen:** PASS (glowing blue `X`, pink-red `O`, emerald winning line `(0, 1, 2)`, move history, restart)
- **Play Game — Quantum Mode, Live Circuit, Entanglement Graph & Collapse:** PASS (cyan selection glow, shared pending marks `X1 O2`, purple collapse banner, 3 before/after snapshot tabs)
- **Quantum Lab:** PASS (Bell-state `1024` shots, exact `0.500/0.500` probabilities, `531/493` sampled counts)
- **Game Analytics:** PASS (live session metrics with zero hardcoded demo statistics, bar charts, collapse event history table)
- **How to Play & About Project:** PASS (3-move cycle diagram, simulator disclaimer, full documentation cards)
- **Session Isolation & Rerun Idempotency:** Verified via `AppTest` (independent sessions, bare reruns never duplicate moves, Classical & Quantum modes independent)

---

## 6. Screenshot Inventory (`screenshots/`)

| File | Source | Description |
| :--- | :--- | :--- |
| `01_home.png` | Live browser capture | Home page at `1280×800` after header/card polish fixes |
| `02_classical_game.png` | Live browser capture | Desktop Classical Mode with glowing blue X and pink-red O |
| `03_quantum_game.png` | Engine render (dark theme) | Quantum board with pending marks `X1`, `O2` before collapse |
| `04_superposition.png` | Engine render (Qiskit `Statevector`) | Isolated move `X(0,4)` exact 50/50 probabilities |
| `05_cycle_detection.png` | Engine render (NetworkX) | Standard 3-move cycle `[0, 1, 2]` highlighted in purple |
| `06_quantum_collapse.png` | Engine render (`QuantumGame`) | Actual Qiskit collapse result (`bits=111`, `rejection_sampling`) |
| `07_quantum_circuit.png` | Engine render (Qiskit MPL) | 3-move active quantum circuit (`M1–M3`) |
| `08_entanglement_graph.png` | Engine render (NetworkX) | Multi-component graph: cycle `[0,1,2]`, branch `2–5`, parallel `6–7` |
| `09_quantum_lab.png` | Engine render (`StatevectorSampler`) | Bell-state `|Φ⁺⟩` 1,024-shot histogram |
| `10_measurement_histogram.png` | Engine render (`StatevectorSampler`) | 3-move cycle 1,024-shot ancilla histogram (valid vs collision) |
| `11_game_analytics.png` | Engine render (Matplotlib) | Cumulative quantum gate usage bar chart |
| `12_winner_screen.png` | Engine render (Matplotlib) | Winning board highlight (`Player X Wins!`, line `0, 1, 2`) |

*(Note: `01_home.png` and `02_classical_game.png` are live browser captures; `03`–`12` are generated directly from the live Python/Qiskit/NetworkX engines with `dark_mode=True` for crisp presentation quality. Prior Phase 3–6 captures also remain preserved in `screenshots/`.)*

---

## 7. Known Limitations & Technical Honesty

- **Quantum simulator vs. physical hardware:** All circuits execute via Qiskit 2.x `StatevectorSampler` and `Statevector` on classical CPU hardware (ideal, noise-free simulation), not physical quantum hardware.
- **Hybrid collision-free collapse:** Bounded rejection sampling with normalized feasible-statevector fallback is a documented hybrid quantum-classical game rule, not automatic physical post-selection.
- **Wide tables at narrow viewports:** Streamlit DataFrames (`Live Move History`, `Collapse Event History`) scroll horizontally inside their containers on narrow/mobile screens.
- **Code coverage:** `pytest-cov` / `coverage` is not installed, so exact line-coverage percentage is intentionally omitted rather than estimated.
- **No external deployment or GitHub push** performed, as requested.

## 8. Acknowledgements

Built using Qiskit SDK 2.x, Qiskit Aer, NetworkX, Streamlit, NumPy, Matplotlib, `pylatexenc`, and Pytest, with inspiration from Allan Goff's Quantum Tic-Tac-Toe. Implementation, debugging, testing, and documentation were developed collaboratively with Antigravity (Google DeepMind) and verified through automated tests and live browser QA.
