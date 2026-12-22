# System Architecture — Q-Tac-Toe

## High-Level Architecture

```mermaid
flowchart LR
    subgraph UI["Presentation Layer"]
        APP["app.py\n(Streamlit 6-Page Dashboard)"]
        CLI1["game_logic.py\n(Classical CLI)"]
        CLI2["quantum_game.py\n(Quantum CLI / Demo)"]
    end

    subgraph CORE["Game & Simulation Core"]
        QG["QuantumGame\n(quantum_game.py)"]
        TG["TicTacToe\n(game_logic.py)"]
        QE["QuantumEngine\n(quantum_engine.py)"]
        GE["GraphEngine\n(graph_engine.py)"]
    end

    subgraph RENDER["Visualization Layer"]
        VIZ["visualization.py\n(Dark & Light Matplotlib)"]
    end

    APP --> TG
    APP --> QG
    APP --> VIZ
    CLI1 --> TG
    CLI2 --> QG
    QG --> TG
    QG --> QE
    QG --> GE
    QE --> VIZ
    GE --> VIZ
```

## Module Responsibilities

### `game_logic.py` — `TicTacToe`
- Owns the 3×3 board state (`list[str]` of length 9 indexed `0`–`8`), active player (`"X"`/`"O"`), move validation, player switching, all 8 winning lines, draw detection, and reset.
- Used standalone in Classical Mode and reused by `QuantumGame` for permanent board storage and win patterns.

### `quantum_engine.py` — `QuantumEngine` & `QuantumMove`
- Maintains a measurement-free active circuit with named registers: `board` (9 qubits), `ancilla` (9 qubits), `c_board` (9 classical bits), `c_ancilla` (9 classical bits).
- Applies the superposition gate sequence `H(anc) → CX(anc, cell_a) → X(anc) → CX(anc, cell_b) → X(anc)` per move with an optional global `move_id`.
- Provides exact `Statevector` probability inspection and `StatevectorSampler` execution.
- **Optimization:** `_build_compact_measurement_circuit()` samples only active (non-idle) qubits on a derived copy and pads idle bits back to `'0'`, preserving identical distributions with ~177× speedup on 3-move circuits.

### `graph_engine.py` — `GraphEngine`
- Maintains an undirected NetworkX `MultiGraph` with 9 nodes (`0`–`8`).
- Stores each pending quantum move as a uniquely keyed edge (`key=move_id`) carrying `move_id`, `player`, `cell_a`, `cell_b`, `ancilla_qubit`, and `status`.
- Detects **parallel 2-edge cycles** directly from MultiGraph edge multiplicity and **standard 3+ cell cycles** via simple-graph projection + `nx.cycle_basis()`.
- Extracts the entire affected connected component (including attached branches) while isolating unrelated components.

### `quantum_game.py` — `QuantumGame` & `CollapseResolutionError`
- Coordinates `TicTacToe`, `QuantumEngine`, and `GraphEngine` atomically.
- Tracks permanent `move_log`, `collapse_history`, pre-collapse `circuit_snapshots`, and `cell_move_ids`.
- Executes hybrid collision-free collapse (`measure_component` → `resolve_collapse` → atomic `update_classical_board`).
- Compacts the active `QuantumEngine` after each collapse so ancilla qubits are reclaimed without losing global move IDs or pending moves.
- Implements simultaneous winner tie-breaking (earliest latest move ID) and final deterministic classical cell placement.

### `visualization.py`
- Supports both light mode (demos/reports) and `dark_mode=True` (Streamlit UI).
- Renders Qiskit circuit diagrams (`pylatexenc` + Matplotlib), measurement histograms, theoretical probability distributions, 3×3 entanglement dependency graphs with curved parallel/collinear-skip arcs, classical board views, and analytics bar charts.
- Encodes figures to PNG bytes via `figure_to_png_bytes(..., close=True)` to prevent memory leaks.

### `app.py`
- Stateless script orchestrating 6 pages over per-session `st.session_state`:
  - `Home`, `Play Game` (Quantum & Classical), `Quantum Lab`, `Game Analytics`, `How to Play`, `About Project`.
- Uses native `.st-key-*` button styling for glowing cells and horizontal mobile 3×3 rows.
- Never duplicates game rules and never caches random `StatevectorSampler` shot outcomes.

## Session State Isolation
- Each browser session instantiates its own `QuantumGame`, `TicTacToe`, selection list, logs, and cumulative `stats` dictionary inside `st.session_state`.
- No mutable game objects are stored at module scope, preventing cross-user leakage on cloud deployments.
