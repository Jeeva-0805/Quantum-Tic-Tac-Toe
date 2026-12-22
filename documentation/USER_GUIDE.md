# User Guide — Q-Tac-Toe

## Launching the App

```bash
python -m streamlit run app.py
```

Open the local URL printed by Streamlit (typically `http://localhost:8501`).

## Navigation Pages

1. **Home:** Branding, overview, quick-launch buttons (`Play Quantum Mode`, `Play Classical Mode`, `Explore Quantum Lab`), quantum concept cards, and tech stack badges.
2. **Play Game:** Toggle between **Quantum Mode** and **Classical Mode**.
3. **Quantum Lab:** Standalone Qiskit 2.x playground.
4. **Game Analytics:** Live session stats, bar charts, active statevector probabilities, and collapse event history.
5. **How to Play:** Concise rules and visual 3-move cycle diagram.
6. **About Project:** Architecture, limitations, simulator notice, and acknowledgements.

## Playing Classical Mode
1. Click any empty cell (`0`–`8`) to place a permanent blue **X** or pink-red **O**.
2. Turns alternate automatically.
3. Three in a row, column, or diagonal highlights in emerald green and ends the match.
4. Click **Restart Game** or **New Game** to play again.

## Playing Quantum Mode
1. Player **X** starts. Click **two different unoccupied cells** (selected cells glow cyan with `★`).
2. Click **Confirm Quantum Move** (or **Clear Selection** to change your mind).
3. Pending marks appear inside cells as `X1`, `O2`, `X3`, etc. Multiple pending marks may share the same empty cell.
4. The **Live Entanglement Graph** and expandable **Live Quantum Circuit** update automatically after every move.
5. When a move closes a **parallel (2-edge)** or **standard (3+ cell)** cycle:
   - A purple **Cycle Detected** banner displays the cycle cells, Qiskit resolution method, measured bitstring, rejected attempts, and resolved cell assignments.
   - Expand **Inspect Before-and-After Collapse Snapshots** to browse the *Pre-Collapse Circuit*, *Pre-Collapse Graph*, and *Post-Collapse Board*.
6. If only **1** unoccupied cell remains and no pending moves exist, select that cell and click **Place Final Classical Mark**.
7. If both players complete three-in-a-row during the same collapse, the line with the **earliest latest move ID** wins (exact tie → draw).
8. Use **Export CSV** or **Export JSON** under **Live Move History** to save game records.

## Using Quantum Lab
1. Choose one of four experiments:
   - **Hadamard Gate (H)**
   - **Superposition (2-Cell Q-Tac-Toe Move)**
   - **Bell-State Entanglement**
   - **Quantum Measurement**
2. Select simulation shots (`128`, `256`, `512`, `1024`, or `2048`).
3. Click **Run Simulation** to inspect the circuit diagram, exact theoretical `Statevector` probabilities, and fresh `StatevectorSampler` measurement counts.
