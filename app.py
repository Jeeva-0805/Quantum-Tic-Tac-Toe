"""Q-Tac-Toe — Quantum Tic-Tac-Toe: Premium Gaming UI & Streamlit Dashboard.

Phase 6 connects the existing modular backend engines:
- Classical gameplay: ``game_logic.TicTacToe``
- Quantum circuit & simulation: ``quantum_engine.QuantumEngine``
- Dependency graph & cycle detection: ``graph_engine.GraphEngine``
- Integrated collapse game engine: ``quantum_game.QuantumGame``
- Visualizations: ``visualization``

All quantum measurements are genuinely executed via Qiskit 2.x
``StatevectorSampler`` and ``Statevector`` on a classical simulator —
not physical quantum hardware.
"""

from __future__ import annotations

import csv
import io
import json
from typing import Any, Dict, List, Optional, Tuple

import matplotlib

matplotlib.use("Agg")

import streamlit as st
from qiskit import QuantumCircuit
from qiskit.primitives import StatevectorSampler
from qiskit.quantum_info import Statevector

from game_logic import TicTacToe
from graph_engine import GraphEngine
from quantum_engine import QuantumEngine
from quantum_game import CollapseResolutionError, QuantumGame
from visualization import (
    circuit_to_text,
    figure_to_png_bytes,
    plot_analytics_bar_chart,
    plot_classical_board,
    plot_entanglement_graph,
    plot_measurement_histogram,
    plot_probability_distribution,
    render_circuit_figure,
)

# ------------------------------------------------------------------
# Page Config & Theme CSS
# ------------------------------------------------------------------

st.set_page_config(
    page_title="Q-Tac-Toe — Quantum Tic-Tac-Toe",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAV_PAGES = [
    "Home",
    "Play Game",
    "Quantum Lab",
    "Game Analytics",
    "How to Play",
    "About Project",
]

NAV_ICONS = {
    "Home": "🏠",
    "Play Game": "🎮",
    "Quantum Lab": "🧪",
    "Game Analytics": "📊",
    "How to Play": "📖",
    "About Project": "ℹ️",
}

QUANTUM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600;700&family=Space+Grotesk:wght@600;700&display=swap');

:root {
    --bg-deep: #050816;
    --bg-navy: #0a0f24;
    --card-bg: rgba(15, 23, 42, 0.72);
    --card-border: rgba(148, 163, 184, 0.16);
    --cyan: #22d3ee;
    --purple: #a855f7;
    --x-blue: #38bdf8;
    --o-pink: #fb7185;
    --emerald: #34d399;
    --text-main: #f1f5f9;
    --text-muted: #94a3b8;
}

/* Global canvas */
.stApp {
    background:
        radial-gradient(circle at 12% 10%, rgba(168, 85, 247, 0.16), transparent 36%),
        radial-gradient(circle at 88% 8%, rgba(34, 211, 238, 0.14), transparent 38%),
        linear-gradient(180deg, #050816 0%, #090e21 55%, #060919 100%);
    color: var(--text-main);
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] {
    background: rgba(5, 8, 22, 0.65);
    backdrop-filter: blur(8px);
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #070b1e 0%, #0b1126 100%);
    border-right: 1px solid rgba(34, 211, 238, 0.16);
}
section[data-testid="stSidebar"] .stMarkdown,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] p {
    color: #e2e8f0;
}

.block-container {
    padding-top: 3.6rem;
    padding-bottom: 2.5rem;
    max-width: 1320px;
}

h1, h2, h3 {
    font-family: 'Space Grotesk', 'Inter', sans-serif !important;
    color: #f8fafc !important;
    letter-spacing: -0.02em;
}

code, pre {
    font-family: 'JetBrains Mono', monospace !important;
}

/* Brand */
.qt-brand-box {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 14px;
    border-radius: 14px;
    background: rgba(15, 23, 42, 0.8);
    border: 1px solid rgba(34, 211, 238, 0.28);
    margin-bottom: 14px;
    box-shadow: 0 0 24px rgba(34, 211, 238, 0.08);
}
.qt-brand-icon {
    width: 40px;
    height: 40px;
    border-radius: 10px;
    background: linear-gradient(135deg, rgba(168, 85, 247, 0.35), rgba(34, 211, 238, 0.3));
    border: 1px solid rgba(34, 211, 238, 0.5);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 20px;
}
.qt-brand-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 1.2rem;
    font-weight: 700;
    color: #f8fafc;
    line-height: 1.1;
}
.qt-brand-sub {
    font-size: 0.72rem;
    color: #22d3ee;
    letter-spacing: 0.06em;
    text-transform: uppercase;
}

/* Hero card */
.qt-hero {
    padding: 36px 38px;
    border-radius: 20px;
    background: rgba(12, 18, 38, 0.78);
    backdrop-filter: blur(14px);
    border: 1px solid rgba(168, 85, 247, 0.32);
    box-shadow: 0 12px 42px rgba(0, 0, 0, 0.45), 0 0 38px rgba(34, 211, 238, 0.08);
    margin-bottom: 22px;
}
.qt-hero-badge {
    display: inline-block;
    padding: 5px 12px;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #22d3ee;
    background: rgba(34, 211, 238, 0.12);
    border: 1px solid rgba(34, 211, 238, 0.35);
    margin-bottom: 14px;
}
.qt-hero-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 2.75rem;
    font-weight: 700;
    color: #f8fafc;
    margin: 0 0 8px 0;
    line-height: 1.08;
}
.qt-accent-cyan { color: #22d3ee; }
.qt-accent-purple { color: #c084fc; }
.qt-hero-tagline {
    font-size: 1.2rem;
    font-weight: 500;
    color: #c084fc;
    margin-bottom: 12px;
}
.qt-hero-desc {
    color: #cbd5e1;
    font-size: 0.98rem;
    max-width: 720px;
    line-height: 1.62;
    margin-bottom: 0;
}

/* Glass cards */
.qt-card {
    padding: 20px 22px;
    border-radius: 16px;
    background: var(--card-bg);
    backdrop-filter: blur(12px);
    border: 1px solid var(--card-border);
    box-shadow: 0 8px 28px rgba(0, 0, 0, 0.32);
    height: 100%;
    min-height: 148px;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    transition: border-color 0.2s ease, transform 0.2s ease;
    margin-bottom: 12px;
}
.qt-card:hover {
    border-color: rgba(34, 211, 238, 0.42);
}
.qt-card-icon {
    font-size: 1.55rem;
    margin-bottom: 8px;
}
.qt-card-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 1.08rem;
    font-weight: 700;
    color: #f8fafc;
    margin-bottom: 6px;
}
.qt-card-text {
    color: #cbd5e1;
    font-size: 0.9rem;
    line-height: 1.55;
    margin: 0;
}

/* Metric tiles */
.qt-metric {
    padding: 14px 12px;
    border-radius: 14px;
    background: rgba(15, 23, 42, 0.78);
    border: 1px solid rgba(148, 163, 184, 0.18);
    text-align: center;
    margin-bottom: 10px;
    min-height: 92px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
}
.qt-metric-val {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.55rem;
    font-weight: 700;
    color: #f8fafc;
    line-height: 1.2;
}
.qt-metric-lbl {
    font-size: 0.74rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #94a3b8;
    margin-top: 4px;
}

/* Tech pill */
.qt-pill {
    display: inline-block;
    padding: 6px 12px;
    margin: 4px 6px 4px 0;
    border-radius: 999px;
    font-size: 0.8rem;
    font-weight: 600;
    color: #e2e8f0;
    background: rgba(30, 41, 59, 0.85);
    border: 1px solid rgba(148, 163, 184, 0.25);
}

/* Status banner */
.qt-status-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 14px 18px;
    border-radius: 14px;
    background: rgba(15, 23, 42, 0.82);
    border: 1px solid rgba(34, 211, 238, 0.26);
    margin-bottom: 14px;
}
.qt-player-x { color: #38bdf8; font-weight: 700; }
.qt-player-o { color: #fb7185; font-weight: 700; }

/* Collapse / Winner banners */
.qt-collapse-banner {
    padding: 16px 20px;
    border-radius: 14px;
    background: rgba(59, 7, 100, 0.48);
    border: 1px solid rgba(192, 132, 252, 0.65);
    box-shadow: 0 0 24px rgba(168, 85, 247, 0.18);
    margin: 12px 0 16px 0;
    color: #f3e8ff;
}
.qt-winner-banner {
    padding: 18px 22px;
    border-radius: 16px;
    background: rgba(6, 78, 59, 0.45);
    border: 1px solid rgba(52, 211, 153, 0.65);
    box-shadow: 0 0 28px rgba(52, 211, 153, 0.18);
    margin: 12px 0 16px 0;
    text-align: center;
}
.qt-draw-banner {
    padding: 18px 22px;
    border-radius: 16px;
    background: rgba(30, 41, 59, 0.72);
    border: 1px solid rgba(251, 191, 36, 0.55);
    margin: 12px 0 16px 0;
    text-align: center;
}

/* Gaming board buttons */
div[data-testid="stButton"] button {
    border-radius: 12px;
    font-weight: 600;
    border: 1px solid rgba(148, 163, 184, 0.28);
    background: rgba(15, 23, 42, 0.85);
    color: #f1f5f9;
    transition: all 0.16s ease;
}
div[data-testid="stButton"] button:hover {
    border-color: #22d3ee;
    box-shadow: 0 0 14px rgba(34, 211, 238, 0.28);
    color: #f8fafc;
}
div[data-testid="stButton"] button[kind="primary"] {
    background: linear-gradient(135deg, #7c3aed 0%, #0891b2 100%);
    border: 1px solid rgba(34, 211, 238, 0.6);
    color: #ffffff;
    box-shadow: 0 0 18px rgba(168, 85, 247, 0.28);
}
div[data-testid="stButton"] button[kind="primary"]:hover {
    box-shadow: 0 0 24px rgba(34, 211, 238, 0.45);
}

/* Board cell base styling using native Streamlit .st-key-* wrappers */
div[class*="st-key-q_cell_"] button,
div[class*="st-key-c_cell_"] button {
    min-height: 112px !important;
    font-size: 1.05rem !important;
    line-height: 1.38 !important;
    white-space: pre-line !important;
    font-family: 'JetBrains Mono', monospace !important;
    background: rgba(15, 23, 42, 0.88) !important;
    border: 1.5px solid rgba(148, 163, 184, 0.28) !important;
    color: #e2e8f0 !important;
}
div[class*="st-key-q_cell_"] button p,
div[class*="st-key-c_cell_"] button p {
    white-space: pre-line !important;
    line-height: 1.35 !important;
    margin: 0 !important;
}

/* Keep 3x3 board rows side-by-side even on mobile */
div[class*="st-key-q_row_"] [data-testid="stHorizontalBlock"],
div[class*="st-key-c_row_"] [data-testid="stHorizontalBlock"] {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    gap: 8px !important;
}
div[class*="st-key-q_row_"] [data-testid="stColumn"],
div[class*="st-key-c_row_"] [data-testid="stColumn"] {
    flex: 1 1 0% !important;
    min-width: 0 !important;
    width: 33.33% !important;
}

/* Responsive mobile tuning */
@media (max-width: 768px) {
    .qt-hero { padding: 22px 18px; }
    .qt-hero-title { font-size: 2rem; }
    div[class*="st-key-q_cell_"] button,
    div[class*="st-key-c_cell_"] button {
        min-height: 82px !important;
        padding: 6px 4px !important;
        font-size: 0.84rem !important;
    }
}
</style>
"""

st.markdown(QUANTUM_CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------
# Session State Management (per browser session — never shared globals)
# ------------------------------------------------------------------

def _init_session_state() -> None:
    defaults: Dict[str, Any] = {
        "page": "Home",
        "game_mode": "Quantum Mode",
        "quantum_game": None,
        "classical_game": None,
        "selected_cells": [],
        "feedback": None,  # tuple (level, message)
        "last_collapse_event": None,
        "quantum_outcome_recorded": False,
        "classical_outcome_recorded": False,
        "stats": {
            "x_wins": 0,
            "o_wins": 0,
            "draws": 0,
            "quantum_games_completed": 0,
            "classical_games_completed": 0,
            "total_collapses": 0,
            "total_cycles_detected": 0,
            "total_rejected_attempts": 0,
            "total_classical_moves": 0,
        },
        "lab_result": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

    if st.session_state["quantum_game"] is None:
        st.session_state["quantum_game"] = QuantumGame()
    if st.session_state["classical_game"] is None:
        st.session_state["classical_game"] = TicTacToe()


_init_session_state()


def _navigate(page_name: str, mode: Optional[str] = None) -> None:
    st.session_state["page"] = page_name
    st.session_state["sidebar_nav_radio"] = page_name
    if mode is not None:
        st.session_state["game_mode"] = mode
        st.session_state["play_mode_radio"] = mode
    st.session_state["feedback"] = None


def _reset_quantum_game() -> None:
    st.session_state["quantum_game"].reset_game()
    st.session_state["selected_cells"] = []
    st.session_state["last_collapse_event"] = None
    st.session_state["quantum_outcome_recorded"] = False
    st.session_state["feedback"] = ("info", "Started a fresh Quantum Mode match. Player X goes first.")


def _reset_classical_game() -> None:
    st.session_state["classical_game"].reset_game()
    st.session_state["classical_outcome_recorded"] = False
    st.session_state["feedback"] = ("info", "Started a fresh Classical Mode match. Player X goes first.")


def _record_quantum_outcome_if_needed(game: QuantumGame) -> None:
    if game.game_over and not st.session_state["quantum_outcome_recorded"]:
        stats = st.session_state["stats"]
        if game.winner == "X":
            stats["x_wins"] += 1
        elif game.winner == "O":
            stats["o_wins"] += 1
        elif game.is_draw:
            stats["draws"] += 1
        stats["quantum_games_completed"] += 1
        st.session_state["quantum_outcome_recorded"] = True


def _record_classical_outcome_if_needed(game: TicTacToe) -> None:
    if game.is_game_over() and not st.session_state["classical_outcome_recorded"]:
        stats = st.session_state["stats"]
        winner = game.check_winner()
        if winner == "X":
            stats["x_wins"] += 1
        elif winner == "O":
            stats["o_wins"] += 1
        elif game.check_draw():
            stats["draws"] += 1
        stats["classical_games_completed"] += 1
        st.session_state["classical_outcome_recorded"] = True


# ------------------------------------------------------------------
# Safe Deterministic Visualization Helpers (never cache random samples)
# ------------------------------------------------------------------

def _render_circuit_png(circuit: QuantumCircuit, title: str, idle_wires: bool = False) -> bytes:
    fig = render_circuit_figure(circuit, idle_wires=idle_wires, title=title, dark_mode=True)
    return figure_to_png_bytes(fig, dpi=140, close=True)


def _render_graph_png(
    graph_engine: GraphEngine,
    title: str,
    cycle_cells: Optional[List[int]] = None,
    cycle_moves: Optional[List[int]] = None,
    component_cells: Optional[List[int]] = None,
    classical_cells: Optional[List[int]] = None,
) -> bytes:
    fig = plot_entanglement_graph(
        graph_engine.graph,
        title=title,
        cycle_cells=cycle_cells,
        cycle_moves=cycle_moves,
        component_cells=component_cells,
        classical_cells=classical_cells,
        dark_mode=True,
    )
    return figure_to_png_bytes(fig, dpi=140, close=True)


@st.cache_data(show_spinner=False)
def _cached_example_cycle_png() -> bytes:
    """Deterministic 3-move cycle diagram for the How to Play page."""
    ge = GraphEngine()
    ge.add_quantum_move(move_id=1, player="X", cell_a=0, cell_b=1, ancilla_qubit=0)
    ge.add_quantum_move(move_id=2, player="O", cell_a=1, cell_b=2, ancilla_qubit=1)
    ge.add_quantum_move(move_id=3, player="X", cell_a=2, cell_b=0, ancilla_qubit=2)
    return _render_graph_png(
        ge,
        title="Example 3-Move Cycle: X(0,1) → O(1,2) → X(2,0)",
        cycle_cells=ge.get_cycle_cells(),
        cycle_moves=ge.get_cycle_moves(),
        component_cells=ge.get_connected_component(),
    )


def _metric_card(label: str, value: Any, color: str = "#f8fafc") -> str:
    return (
        f'<div class="qt-metric">'
        f'<div class="qt-metric-val" style="color:{color};">{value}</div>'
        f'<div class="qt-metric-lbl">{label}</div>'
        f'</div>'
    )


# ------------------------------------------------------------------
# Board Click Callbacks (responsive single-click updates)
# ------------------------------------------------------------------

def _toggle_quantum_cell(cell_idx: int) -> None:
    game: QuantumGame = st.session_state["quantum_game"]
    if game.game_over or game.classical_game.board[cell_idx] != "":
        return

    selected: List[int] = list(st.session_state["selected_cells"])
    available = game.get_available_cells()
    final_single_cell = len(available) == 1 and not game.get_pending_moves()

    if cell_idx in selected:
        selected.remove(cell_idx)
        st.session_state["feedback"] = None
    elif final_single_cell:
        selected = [cell_idx]
        st.session_state["feedback"] = None
    elif len(selected) < 2:
        selected.append(cell_idx)
        st.session_state["feedback"] = None
    else:
        st.session_state["feedback"] = (
            "warning",
            "You already selected 2 cells. Click a selected cell to deselect it or click Clear Selection.",
        )
    st.session_state["selected_cells"] = selected


def _confirm_quantum_move() -> None:
    game: QuantumGame = st.session_state["quantum_game"]
    selected: List[int] = list(st.session_state["selected_cells"])
    available = game.get_available_cells()
    final_single_cell = len(available) == 1 and not game.get_pending_moves()

    if game.game_over:
        st.session_state["feedback"] = ("warning", "Game is already over. Start a new game to play again.")
        return

    if final_single_cell:
        if len(selected) != 1:
            st.session_state["feedback"] = (
                "warning",
                f"Only 1 empty cell remains ({available[0]}). Select it and place the final classical mark.",
            )
            return
        res = game.make_classical_move(selected[0])
        if res["success"]:
            st.session_state["selected_cells"] = []
            st.session_state["feedback"] = (
                "success",
                f"Final deterministic mark placed at cell {selected[0]}.",
            )
            _record_quantum_outcome_if_needed(game)
        else:
            st.session_state["feedback"] = ("error", res["error"])
        return

    if len(selected) != 2:
        st.session_state["feedback"] = (
            "warning",
            "Select exactly 2 different unoccupied cells before confirming a quantum move.",
        )
        return

    try:
        with st.spinner("Running Qiskit StatevectorSampler..."):
            res = game.make_quantum_move(selected[0], selected[1])
    except CollapseResolutionError as exc:
        st.session_state["feedback"] = ("error", f"Collapse resolution error: {exc}")
        return
    except Exception as exc:  # pragma: no cover - defensive runtime guard
        st.session_state["feedback"] = ("error", f"Quantum simulator error: {exc}")
        return

    if not res["success"]:
        st.session_state["feedback"] = ("error", res["error"])
        return

    st.session_state["selected_cells"] = []
    move = res["move"]

    if res["cycle_detected"] and res["collapse_event"]:
        event = res["collapse_event"]
        st.session_state["last_collapse_event"] = event
        st.session_state["stats"]["total_collapses"] += 1
        st.session_state["stats"]["total_cycles_detected"] += 1
        st.session_state["stats"]["total_rejected_attempts"] += event["rejected_attempts"]
        st.session_state["feedback"] = (
            "success",
            f"Move M{move['move_id']} ({move['player']}) triggered a {event['cycle_type']} cycle collapse!",
        )
    else:
        st.session_state["feedback"] = (
            "info",
            f"Move M{move['move_id']}: Player {move['player']} placed a superposition across cells ({move['cell_a']}, {move['cell_b']}).",
        )

    for extra in res.get("extra_collapses", []):
        st.session_state["last_collapse_event"] = extra
        st.session_state["stats"]["total_collapses"] += 1
        st.session_state["stats"]["total_rejected_attempts"] += extra["rejected_attempts"]

    _record_quantum_outcome_if_needed(game)


def _clear_selection() -> None:
    st.session_state["selected_cells"] = []
    st.session_state["feedback"] = None


def _click_classical_cell(cell_idx: int) -> None:
    c_game: TicTacToe = st.session_state["classical_game"]
    if c_game.make_move(cell_idx):
        st.session_state["stats"]["total_classical_moves"] += 1
        st.session_state["feedback"] = None
        _record_classical_outcome_if_needed(c_game)
    else:
        st.session_state["feedback"] = ("error", c_game.last_error or "Invalid move.")


# ------------------------------------------------------------------
# Sidebar Navigation
# ------------------------------------------------------------------

def _render_sidebar() -> str:
    with st.sidebar:
        st.markdown(
            """
            <div class="qt-brand-box">
                <div class="qt-brand-icon">⚛️</div>
                <div>
                    <div class="qt-brand-title">Q-Tac-Toe</div>
                    <div class="qt-brand-sub">Quantum Strategy</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if "sidebar_nav_radio" not in st.session_state:
            st.session_state["sidebar_nav_radio"] = st.session_state["page"]
        selected_page = st.radio(
            "Navigation",
            options=NAV_PAGES,
            format_func=lambda p: f"{NAV_ICONS[p]}  {p}",
            label_visibility="collapsed",
            key="sidebar_nav_radio",
        )
        if selected_page != st.session_state["page"]:
            st.session_state["page"] = selected_page
            st.session_state["feedback"] = None

        st.markdown("---")
        q_game: QuantumGame = st.session_state["quantum_game"]
        c_game: TicTacToe = st.session_state["classical_game"]

        st.markdown("**Active Session Status**")
        st.caption(
            f"Mode: **{st.session_state['game_mode']}**  \n"
            f"Quantum Turn: **Player {q_game.current_player}** ({len(q_game.move_log)} moves)  \n"
            f"Pending Quantum: **{len(q_game.get_pending_moves())}**  \n"
            f"Classical Turn: **Player {c_game.current_player}** ({len(c_game.move_history)} moves)"
        )

        st.markdown("---")
        st.caption(
            "Powered by **Qiskit 2.x** (`StatevectorSampler`). "
            "Runs on an ideal classical quantum simulator."
        )
    return st.session_state["page"]


# ------------------------------------------------------------------
# Export Helpers
# ------------------------------------------------------------------

def _build_export_records(game: QuantumGame) -> List[Dict[str, Any]]:
    collapse_by_move: Dict[int, Dict[str, Any]] = {}
    for ev in game.get_collapse_history():
        for mid in ev["component_moves"]:
            collapse_by_move[mid] = ev

    rows: List[Dict[str, Any]] = []
    for move in game.get_move_log():
        ev = collapse_by_move.get(move["move_id"])
        selected_str = (
            f"({move['cell_a']}, {move['cell_b']})"
            if move["cell_b"] is not None
            else f"({move['cell_a']})"
        )
        rows.append(
            {
                "move_number": move["move_id"],
                "player": move["player"],
                "kind": move["kind"],
                "selected_cells": selected_str,
                "status": move["status"],
                "cycle_detected": bool(ev and move["move_id"] in ev.get("cycle_moves", [])),
                "cycle_type": ev.get("cycle_type") if ev else None,
                "measurement_bit": move.get("measured_ancilla_bit"),
                "component_bitstring": ev.get("measured_bitstring") if ev else None,
                "resolved_cell": move.get("resolved_cell"),
                "collapse_event_id": ev.get("collapse_index") if ev else None,
            }
        )
    return rows


def _records_to_csv(records: List[Dict[str, Any]]) -> str:
    if not records:
        return ""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(records[0].keys()))
    writer.writeheader()
    writer.writerows(records)
    return buf.getvalue()


# ------------------------------------------------------------------
# Page 1: Home
# ------------------------------------------------------------------

def _render_home_page() -> None:
    st.markdown(
        """
        <div class="qt-hero">
            <div class="qt-hero-badge">⚛️ Interactive Quantum Computing Project</div>
            <h1 class="qt-hero-title">Q-<span class="qt-accent-cyan">Tac</span>-<span class="qt-accent-purple">Toe</span></h1>
            <div class="qt-hero-tagline">Where Strategy Meets Quantum Mechanics.</div>
            <p class="qt-hero-desc">
                Play a real Qiskit-powered Quantum Tic-Tac-Toe game where every move places a
                superposition across two cells, creates logical dependency graphs tracked by NetworkX,
                and triggers genuine <code>StatevectorSampler</code> measurement collapse whenever
                a cycle closes.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3, _ = st.columns([1.2, 1.2, 1.25, 1.35])
    with c1:
        st.button(
            "⚛️ Play Quantum Mode",
            type="primary",
            width="stretch",
            key="home_play_quantum",
            on_click=_navigate,
            args=("Play Game", "Quantum Mode"),
        )
    with c2:
        st.button(
            "🎯 Play Classical Mode",
            width="stretch",
            key="home_play_classical",
            on_click=_navigate,
            args=("Play Game", "Classical Mode"),
        )
    with c3:
        st.button(
            "🧪 Explore Quantum Lab",
            width="stretch",
            key="home_open_lab",
            on_click=_navigate,
            args=("Quantum Lab",),
        )

    st.markdown("### Core Quantum Mechanics")
    f1, f2, f3 = st.columns(3)
    with f1:
        st.markdown(
            """
            <div class="qt-card">
                <div class="qt-card-icon">🌀</div>
                <div class="qt-card-title">Superposition</div>
                <p class="qt-card-text">
                    Each quantum move allocates a dedicated ancilla qubit and applies a
                    Hadamard gate (<code>H</code>), creating an equal 50/50 superposition
                    spanning two chosen board cells simultaneously.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with f2:
        st.markdown(
            """
            <div class="qt-card">
                <div class="qt-card-icon">🔗</div>
                <div class="qt-card-title">Entanglement &amp; Cycles</div>
                <p class="qt-card-text">
                    <code>CNOT</code> and Pauli-<code>X</code> gates correlate each ancilla
                    with its target board qubits. NetworkX tracks logical move dependencies
                    to detect 2-edge parallel and 3+ cell cycles.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with f3:
        st.markdown(
            """
            <div class="qt-card">
                <div class="qt-card-icon">📐</div>
                <div class="qt-card-title">Quantum Measurement</div>
                <p class="qt-card-text">
                    Closing a cycle triggers Qiskit <code>StatevectorSampler</code>
                    measurement with collision-free hybrid resolution, permanently collapsing
                    every move in the affected connected component.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("### Technology Stack")
    pills = [
        "Python 3.13",
        "Qiskit SDK 2.6",
        "Qiskit Aer",
        "StatevectorSampler",
        "NetworkX MultiGraph",
        "Streamlit",
        "NumPy",
        "Matplotlib",
        "Pytest (130+ tests)",
    ]
    st.markdown(
        "".join(f'<span class="qt-pill">{p}</span>' for p in pills),
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------------
# Page 2: Play Game (Quantum & Classical Modes)
# ------------------------------------------------------------------

def _render_feedback() -> None:
    fb = st.session_state.get("feedback")
    if not fb:
        return
    level, msg = fb
    if level == "success":
        st.success(msg)
    elif level == "warning":
        st.warning(msg)
    elif level == "error":
        st.error(msg)
    else:
        st.info(msg)


def _inject_board_cell_styles(
    prefix: str,
    board: List[str],
    winning_line: Optional[Tuple[int, int, int]] = None,
    selected: Optional[List[int]] = None,
    cycle_cells: Optional[List[int]] = None,
) -> None:
    """Apply glowing per-cell CSS directly to native ``.st-key-*`` button containers."""
    win_set = set(winning_line or [])
    sel_set = set(selected or [])
    cyc_set = set(cycle_cells or [])
    rules: List[str] = []

    for idx, mark in enumerate(board):
        selector = f".st-key-{prefix}{idx} button, .st-key-{prefix}{idx} button:disabled"
        if idx in win_set:
            rules.append(
                f"{selector} {{"
                "background: rgba(6, 78, 59, 0.78) !important;"
                "border: 2px solid #34d399 !important;"
                "box-shadow: 0 0 22px rgba(52, 211, 153, 0.45) !important;"
                "color: #ecfdf5 !important;"
                "font-size: 1.45rem !important;"
                "opacity: 1 !important; }"
            )
        elif mark == "X":
            rules.append(
                f"{selector} {{"
                "background: rgba(12, 31, 61, 0.92) !important;"
                "border: 2px solid #38bdf8 !important;"
                "box-shadow: 0 0 14px rgba(56, 189, 248, 0.28) !important;"
                "color: #38bdf8 !important;"
                "font-size: 1.4rem !important;"
                "opacity: 1 !important; }"
            )
        elif mark == "O":
            rules.append(
                f"{selector} {{"
                "background: rgba(59, 10, 28, 0.92) !important;"
                "border: 2px solid #fb7185 !important;"
                "box-shadow: 0 0 14px rgba(251, 113, 133, 0.28) !important;"
                "color: #fb7185 !important;"
                "font-size: 1.4rem !important;"
                "opacity: 1 !important; }"
            )
        elif idx in sel_set:
            rules.append(
                f".st-key-{prefix}{idx} button {{"
                "background: rgba(8, 51, 68, 0.95) !important;"
                "border: 2px solid #22d3ee !important;"
                "box-shadow: 0 0 20px rgba(34, 211, 238, 0.48) !important;"
                "color: #cffafe !important; }"
            )
        elif idx in cyc_set:
            rules.append(
                f".st-key-{prefix}{idx} button {{"
                "border: 2px solid #c084fc !important;"
                "box-shadow: 0 0 16px rgba(168, 85, 247, 0.36) !important; }"
            )

    if rules:
        st.markdown("<style>" + "\n".join(rules) + "</style>", unsafe_allow_html=True)


def _render_classical_mode() -> None:
    c_game: TicTacToe = st.session_state["classical_game"]
    board = c_game.get_board_state()
    winner = c_game.check_winner()
    is_draw = c_game.check_draw()
    game_over = c_game.is_game_over()
    turn_num = len(c_game.move_history) + (0 if game_over else 1)

    p_cls = "qt-player-x" if c_game.current_player == "X" else "qt-player-o"
    status_text = (
        f"Winner: Player {winner}"
        if winner
        else ("Draw!" if is_draw else f'Current Turn: <span class="{p_cls}">Player {c_game.current_player}</span>')
    )
    st.markdown(
        f"""
        <div class="qt-status-bar">
            <div>{status_text}</div>
            <div>Turn <strong>#{turn_num}</strong> &nbsp;|&nbsp; Moves played: <strong>{len(c_game.move_history)}</strong> &nbsp;|&nbsp; Empty cells: <strong>{len(c_game.get_available_moves())}</strong></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if winner:
        st.markdown(
            f'<div class="qt-winner-banner"><h3>🏆 Player {winner} Wins!</h3>'
            f'<p>Winning line: cells {c_game.winning_line}</p></div>',
            unsafe_allow_html=True,
        )
    elif is_draw:
        st.markdown(
            '<div class="qt-draw-banner"><h3>🤝 It\'s a Draw!</h3>'
            '<p>All nine cells are occupied with no three-in-a-row.</p></div>',
            unsafe_allow_html=True,
        )

    _render_feedback()

    left, right = st.columns([1.2, 1.0], gap="large")
    with left:
        _inject_board_cell_styles("c_cell_", board, winning_line=c_game.winning_line)
        for row in range(3):
            with st.container(key=f"c_row_{row}"):
                cols = st.columns(3, gap="small")
                for col in range(3):
                    idx = row * 3 + col
                    mark = board[idx]
                    label = f"{mark}\n[{idx}]" if mark else f"·\n[{idx}]"
                    with cols[col]:
                        st.button(
                            label,
                            key=f"c_cell_{idx}",
                            disabled=game_over or (mark != ""),
                            width="stretch",
                            on_click=_click_classical_cell,
                            args=(idx,),
                        )

        b1, b2 = st.columns(2)
        with b1:
            st.button("🔄 Restart Game", key="c_restart", width="stretch", on_click=_reset_classical_game)
        with b2:
            st.button("✨ New Game", key="c_new", type="primary", width="stretch", on_click=_reset_classical_game)

    with right:
        st.markdown(
            """
            <div class="qt-card">
                <div class="qt-card-title">Classical Mode Rules</div>
                <p class="qt-card-text">
                    Traditional 3×3 Tic-Tac-Toe powered directly by <code>game_logic.TicTacToe</code>.
                    Click any empty cell to place a permanent <span class="qt-player-x">X</span>
                    or <span class="qt-player-o">O</span>. First to align three marks horizontally,
                    vertically, or diagonally wins.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if c_game.move_history:
            st.markdown("#### Classical Move History")
            rows = [
                {"Move #": i + 1, "Player": p, "Cell": c}
                for i, (p, c) in enumerate(c_game.move_history)
            ]
            st.dataframe(rows, width="stretch", hide_index=True)


def _render_move_history_panel(game: QuantumGame) -> None:
    records = _build_export_records(game)
    st.markdown("### 📜 Live Move History")
    if not records:
        st.caption("No moves played yet. Select two cells to place the first quantum move.")
        return

    st.dataframe(records, width="stretch", hide_index=True)

    d1, d2, _ = st.columns([1.0, 1.0, 2.0])
    with d1:
        st.download_button(
            "⬇️ Export CSV",
            data=_records_to_csv(records),
            file_name="qtactoe_move_history.csv",
            mime="text/csv",
            key="dl_history_csv",
            width="stretch",
        )
    with d2:
        payload = {
            "game_state": game.get_game_state(),
            "move_history": records,
            "collapse_history": game.get_collapse_history(),
        }
        st.download_button(
            "⬇️ Export JSON",
            data=json.dumps(payload, indent=2),
            file_name="qtactoe_game_export.json",
            mime="application/json",
            key="dl_history_json",
            width="stretch",
        )


def _render_collapse_spotlight(game: QuantumGame) -> None:
    event = st.session_state.get("last_collapse_event")
    if not event:
        return

    assignments_html = " &nbsp;•&nbsp; ".join(
        f"<strong>M{r['move_id']} ({r['player']})</strong>: anc[{r['ancilla_qubit']}]={r['ancilla_bit']} → Cell <strong>{r['cell']}</strong>"
        for r in event["resolved_moves"]
    )
    st.markdown(
        f"""
        <div class="qt-collapse-banner">
            <div style="font-size:1.05rem;font-weight:700;margin-bottom:6px;">
                ⚡ Cycle Detected — Collapse Event #{event['collapse_index']} ({event['cycle_type']})
            </div>
            <div style="font-size:0.88rem;line-height:1.55;">
                Cycle cells: <code>{event['cycle_cells']}</code> &nbsp;|&nbsp;
                Affected component: <code>{event['component_cells']}</code> (moves <code>{event['component_moves']}</code>)<br/>
                Qiskit Method: <code>{event['method']}</code> &nbsp;|&nbsp;
                Measured bitstring: <code>{event['measured_bitstring']}</code> &nbsp;|&nbsp;
                Rejected attempts: <code>{event['rejected_attempts']}</code><br/>
                Resolved marks: {assignments_html}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    snapshots = game.get_circuit_snapshots()
    snap = next((s for s in snapshots if s["collapse_index"] == event["collapse_index"]), None)
    if snap:
        with st.expander("🔍 Inspect Before-and-After Collapse Snapshots", expanded=False):
            t_circuit, t_graph, t_board = st.tabs(
                ["Pre-Collapse Circuit", "Pre-Collapse Graph", "Post-Collapse Board"]
            )
            with t_circuit:
                png = _render_circuit_png(
                    snap["circuit"],
                    title=f"Pre-Collapse Quantum Circuit — Event #{event['collapse_index']}",
                    idle_wires=False,
                )
                st.image(png, width="stretch")
            with t_graph:
                pre_ge = GraphEngine()
                for edge in snap["graph_state"]["edges"]:
                    pre_ge.add_quantum_move(
                        move_id=edge["move_id"],
                        player=edge["player"],
                        cell_a=edge["cell_a"],
                        cell_b=edge["cell_b"],
                        ancilla_qubit=edge["ancilla_qubit"],
                    )
                g_png = _render_graph_png(
                    pre_ge,
                    title=f"Pre-Collapse Dependency Graph — Cycle {event['cycle_cells']}",
                    cycle_cells=event["cycle_cells"],
                    cycle_moves=event["cycle_moves"],
                    component_cells=event["component_cells"],
                )
                st.image(g_png, width="stretch")
            with t_board:
                fig_b = plot_classical_board(
                    event["board_after"],
                    title=f"Board Immediately After Collapse #{event['collapse_index']}",
                    cell_move_ids={r["cell"]: r["move_id"] for r in event["resolved_moves"]},
                    dark_mode=True,
                )
                st.image(figure_to_png_bytes(fig_b), width="stretch")


def _render_quantum_mode() -> None:
    game: QuantumGame = st.session_state["quantum_game"]
    state = game.get_game_state()
    board = state["board"]
    pending_by_cell = state["pending_by_cell"]
    selected: List[int] = st.session_state["selected_cells"]
    available = state["available_cells"]
    final_single_cell = len(available) == 1 and len(state["pending_moves"]) == 0
    turn_num = state["total_moves"] + (0 if state["game_over"] else 1)

    p_cls = "qt-player-x" if state["current_player"] == "X" else "qt-player-o"
    if state["winner"]:
        turn_label = f"Winner: Player {state['winner']}"
    elif state["is_draw"]:
        turn_label = "Draw!"
    else:
        turn_label = f'Current Turn: <span class="{p_cls}">Player {state["current_player"]}</span>'

    st.markdown(
        f"""
        <div class="qt-status-bar">
            <div>{turn_label}</div>
            <div>
                Turn <strong>#{turn_num}</strong> &nbsp;|&nbsp;
                Pending moves: <strong>{len(state['pending_moves'])}</strong> &nbsp;|&nbsp;
                Collapses: <strong>{state['num_collapses']}</strong> &nbsp;|&nbsp;
                Free ancillas: <strong>{state['available_ancillas']}</strong>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if state["winner"]:
        reason = state["win_reason"] or "Three in a row."
        st.markdown(
            f'<div class="qt-winner-banner"><h3>🏆 Player {state["winner"]} Wins!</h3>'
            f'<p>Winning line: cells {state["winning_line"]} — {reason}</p></div>',
            unsafe_allow_html=True,
        )
    elif state["is_draw"]:
        st.markdown(
            f'<div class="qt-draw-banner"><h3>🤝 Game Draw!</h3>'
            f'<p>{state["draw_reason"] or "All cells filled with no winning line."}</p></div>',
            unsafe_allow_html=True,
        )

    _render_feedback()
    _render_collapse_spotlight(game)

    left, right = st.columns([1.15, 1.05], gap="large")
    with left:
        if final_single_cell and not state["game_over"]:
            st.info(
                f"Only 1 unoccupied cell remains (cell **{available[0]}**). "
                "Select it to place the final deterministic classical mark."
            )
        else:
            sel_text = ", ".join(str(c) for c in selected) if selected else "none"
            st.caption(f"Selected cells ({len(selected)}/2): **{sel_text}**")

        _inject_board_cell_styles(
            "q_cell_",
            board,
            winning_line=state["winning_line"],
            selected=selected,
            cycle_cells=state["graph_state"].get("cycle_cells", []),
        )
        for row in range(3):
            with st.container(key=f"q_row_{row}"):
                cols = st.columns(3, gap="small")
                for col in range(3):
                    idx = row * 3 + col
                    mark = board[idx]
                    p_marks = pending_by_cell.get(idx, [])

                    if mark:
                        mid = state["cell_move_ids"].get(idx)
                        label = f"{mark}\nM{mid} • [{idx}]" if mid is not None else f"{mark}\n[{idx}]"
                    elif p_marks:
                        shown = " ".join(p_marks[:3])
                        extra = f"\n+{len(p_marks)-3} more" if len(p_marks) > 3 else ""
                        sel_tag = " ★" if idx in selected else ""
                        label = f"[{idx}]{sel_tag}\n{shown}{extra}"
                    else:
                        sel_tag = " ★" if idx in selected else ""
                        label = f"[{idx}]{sel_tag}\n·"

                    with cols[col]:
                        st.button(
                            label,
                            key=f"q_cell_{idx}",
                            disabled=state["game_over"] or (mark != ""),
                            width="stretch",
                            on_click=_toggle_quantum_cell,
                            args=(idx,),
                        )

        confirm_label = "Place Final Classical Mark" if final_single_cell else "⚛️ Confirm Quantum Move"
        c1, c2 = st.columns(2)
        with c1:
            st.button(
                confirm_label,
                type="primary",
                key="q_confirm",
                disabled=state["game_over"],
                width="stretch",
                on_click=_confirm_quantum_move,
            )
        with c2:
            st.button(
                "✖️ Clear Selection",
                key="q_clear",
                disabled=state["game_over"] or len(selected) == 0,
                width="stretch",
                on_click=_clear_selection,
            )

        c3, c4 = st.columns(2)
        with c3:
            st.button("🔄 Restart Game", key="q_restart", width="stretch", on_click=_reset_quantum_game)
        with c4:
            st.button("✨ New Game", key="q_new", width="stretch", on_click=_reset_quantum_game)

    with right:
        # Live Entanglement Graph
        st.markdown("#### 🕸️ Live Entanglement Graph")
        g_state = state["graph_state"]
        comps = game.graph_engine.get_independent_components(include_isolated=False)
        st.caption(
            f"Pending edges: **{g_state['num_pending_moves']}** &nbsp;|&nbsp; "
            f"Independent components: **{len(comps)}**"
        )
        graph_png = _render_graph_png(
            game.graph_engine,
            title="Live 3×3 Move Dependency Graph",
            cycle_cells=g_state["cycle_cells"],
            cycle_moves=g_state["cycle_moves"],
            component_cells=g_state["component_cells"],
            classical_cells=g_state["classical_cells"],
        )
        st.image(graph_png, width="stretch")

    st.markdown("---")
    # Live Quantum Circuit Panel
    qc = game.quantum_engine.get_quantum_circuit()
    ops = dict(qc.count_ops())
    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        st.markdown(_metric_card("Total Qubits", qc.num_qubits, "#22d3ee"), unsafe_allow_html=True)
    with m2:
        st.markdown(_metric_card("Circuit Depth", qc.depth(), "#c084fc"), unsafe_allow_html=True)
    with m3:
        st.markdown(_metric_card("H Gates", ops.get("h", 0), "#c084fc"), unsafe_allow_html=True)
    with m4:
        st.markdown(_metric_card("CNOT Gates", ops.get("cx", 0), "#22d3ee"), unsafe_allow_html=True)
    with m5:
        st.markdown(_metric_card("Pauli-X Gates", ops.get("x", 0), "#38bdf8"), unsafe_allow_html=True)

    with st.expander("🧬 Live Quantum Circuit Diagram (Click to Expand / Inspect)", expanded=len(state["pending_moves"]) > 0):
        if len(qc.data) == 0:
            st.caption(
                "Active circuit currently has 0 gates (no pending quantum moves). "
                "Place a quantum move to see H, CNOT, and Pauli-X gates appear live."
            )
            if game.get_circuit_snapshots():
                last_snap = game.get_circuit_snapshots()[-1]
                st.caption(f"Showing last pre-collapse circuit snapshot (Collapse #{last_snap['collapse_index']}):")
                st.image(
                    _render_circuit_png(
                        last_snap["circuit"],
                        title=f"Last Collapse Circuit (#{last_snap['collapse_index']})",
                    ),
                    width="stretch",
                )
        else:
            n_pending = len(state["pending_moves"])
            pending_word = "move" if n_pending == 1 else "moves"
            qc_png = _render_circuit_png(
                qc,
                title=f"Active Quantum Circuit ({n_pending} pending {pending_word})",
                idle_wires=False,
            )
            st.image(qc_png, width="stretch")
            st.code(circuit_to_text(qc, idle_wires=False), language="text")

    st.markdown("---")
    _render_move_history_panel(game)


def _render_play_game_page() -> None:
    st.markdown("## 🎮 Play Game")
    if "play_mode_radio" not in st.session_state:
        st.session_state["play_mode_radio"] = st.session_state["game_mode"]
    mode = st.radio(
        "Select Game Mode",
        options=["Quantum Mode", "Classical Mode"],
        horizontal=True,
        key="play_mode_radio",
    )
    if mode != st.session_state["game_mode"]:
        st.session_state["game_mode"] = mode
        st.session_state["feedback"] = None

    if st.session_state["game_mode"] == "Quantum Mode":
        _render_quantum_mode()
    else:
        _render_classical_mode()


# ------------------------------------------------------------------
# Page 3: Quantum Lab (Independent Educational Sandbox)
# ------------------------------------------------------------------

def _build_lab_circuit(experiment: str) -> Tuple[QuantumCircuit, str, Dict[str, str]]:
    if experiment == "Hadamard Gate (H)":
        qc = QuantumCircuit(1, name="HadamardDemo")
        qc.h(0)
        explanation = (
            "Applies a single Hadamard gate <code>H</code> to <code>|0⟩</code>, creating an equal superposition "
            "<code>(|0⟩ + |1⟩)/√2</code>. Theoretical probabilities are exactly <code>0.500</code> for "
            "<code>|0⟩</code> and <code>0.500</code> for <code>|1⟩</code>."
        )
        labels = {"0": "|0⟩", "1": "|1⟩"}
    elif experiment == "Superposition (2-Cell Q-Tac-Toe Move)":
        # Compact 3-qubit equivalent of the exact Q-Tac-Toe move gate sequence
        qc = QuantumCircuit(3, name="QMove(0,4)")
        qc.h(2)
        qc.cx(2, 0)
        qc.x(2)
        qc.cx(2, 1)
        qc.x(2)
        explanation = (
            "Demonstrates the exact Q-Tac-Toe superposition gate sequence (<code>H → CX → X → CX → X</code>) "
            "on an ancilla (<code>q2</code>) targeting two cells (<code>q0 = cell 0</code>, <code>q1 = cell 4</code>). "
            "Only valid alternative outcomes occur: <code>|101⟩</code> (anc=1 → cell 0) or <code>|010⟩</code> (anc=0 → cell 4)."
        )
        labels = {"101": "anc=1 → cell 0", "010": "anc=0 → cell 4"}
    elif experiment == "Bell-State Entanglement":
        qc = QuantumCircuit(2, name="BellState")
        qc.h(0)
        qc.cx(0, 1)
        explanation = (
            "Creates the maximally entangled Bell state <code>|Φ⁺⟩ = (|00⟩ + |11⟩)/√2</code>. "
            "Measuring qubit 0 immediately determines qubit 1 — <code>|01⟩</code> and <code>|10⟩</code> never occur."
        )
        labels = {"00": "|00⟩", "11": "|11⟩"}
    else:  # Quantum Measurement
        qc = QuantumCircuit(2, name="MeasurementDemo")
        qc.h(0)
        qc.h(1)
        explanation = (
            "Places two qubits into uniform superposition across all four basis states "
            "<code>|00⟩, |01⟩, |10⟩, |11⟩</code> (exact <code>0.250</code> each) and samples them using Qiskit's "
            "<code>StatevectorSampler</code> to show how finite shot counts fluctuate around theoretical probabilities."
        )
        labels = {"00": "|00⟩", "01": "|01⟩", "10": "|10⟩", "11": "|11⟩"}
    return qc, explanation, labels


def _run_lab_experiment(experiment: str, shots: int) -> Dict[str, Any]:
    qc_sv, explanation, label_map = _build_lab_circuit(experiment)
    sv = Statevector.from_instruction(qc_sv)
    raw_probs = sv.probabilities_dict(decimals=6)
    probs = {str(k): float(v) for k, v in raw_probs.items() if float(v) > 0.0}

    qc_meas = qc_sv.copy()
    qc_meas.measure_all()
    sampler = StatevectorSampler()
    pub_result = sampler.run([qc_meas], shots=shots).result()[0]
    counts = {str(k): int(v) for k, v in pub_result.data.meas.get_counts().items()}

    return {
        "experiment": experiment,
        "shots": shots,
        "explanation": explanation,
        "label_map": label_map,
        "circuit": qc_sv,
        "measured_circuit": qc_meas,
        "probabilities": probs,
        "counts": counts,
        "num_qubits": qc_sv.num_qubits,
        "depth": qc_sv.depth(),
        "ops": dict(qc_sv.count_ops()),
    }


def _render_quantum_lab_page() -> None:
    st.markdown("## 🧪 Quantum Lab")
    st.caption(
        "Experiment with real Qiskit 2.x circuits independently of your active game. "
        "Theoretical probabilities come from `Statevector`; histograms come from fresh "
        "`StatevectorSampler` runs (never cached)."
    )

    c1, c2, c3 = st.columns([2.0, 0.95, 1.3])
    with c1:
        experiment = st.selectbox(
            "Choose Quantum Experiment",
            options=[
                "Hadamard Gate (H)",
                "Superposition (2-Cell Q-Tac-Toe Move)",
                "Bell-State Entanglement",
                "Quantum Measurement",
            ],
            key="lab_experiment",
        )
    with c2:
        shots = st.selectbox(
            "Simulation Shots",
            options=[128, 256, 512, 1024, 2048],
            index=3,
            key="lab_shots",
        )
    with c3:
        st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
        run_btn = st.button("⚛️ Run Simulation", type="primary", width="stretch", key="lab_run")

    if run_btn or st.session_state["lab_result"] is None:
        try:
            with st.spinner(f"Executing {experiment} ({shots} shots)..."):
                st.session_state["lab_result"] = _run_lab_experiment(experiment, int(shots))
        except Exception as exc:  # pragma: no cover
            st.error(f"Simulation failed: {exc}")
            return

    res = st.session_state["lab_result"]
    st.markdown(f'<div class="qt-card"><p class="qt-card-text">{res["explanation"]}</p></div>', unsafe_allow_html=True)

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(_metric_card("Qubits", res["num_qubits"], "#22d3ee"), unsafe_allow_html=True)
    with m2:
        st.markdown(_metric_card("Depth", res["depth"], "#c084fc"), unsafe_allow_html=True)
    with m3:
        st.markdown(_metric_card("Shots", res["shots"], "#38bdf8"), unsafe_allow_html=True)
    with m4:
        gates_total = sum(res["ops"].values())
        st.markdown(_metric_card("Gate Count", gates_total, "#34d399"), unsafe_allow_html=True)

    st.image(
        _render_circuit_png(res["measured_circuit"], title=f"{res['experiment']} — Circuit", idle_wires=True),
        width="stretch",
    )

    col_p, col_h = st.columns(2, gap="large")
    fmt = lambda s: res["label_map"].get(s, f"|{s}⟩")
    with col_p:
        fig_prob = plot_probability_distribution(
            res["probabilities"],
            title="Theoretical Statevector Probabilities (Exact)",
            label_formatter=fmt,
            dark_mode=True,
        )
        st.image(figure_to_png_bytes(fig_prob), width="stretch")
    with col_h:
        fig_hist = plot_measurement_histogram(
            res["counts"],
            title=f"Actual StatevectorSampler Counts ({res['shots']} shots)",
            label_formatter=fmt,
            dark_mode=True,
        )
        st.image(figure_to_png_bytes(fig_hist), width="stretch")


# ------------------------------------------------------------------
# Page 4: Game Analytics
# ------------------------------------------------------------------

def _render_analytics_page() -> None:
    st.markdown("## 📊 Game Analytics")
    st.caption(
        "Live metrics combining **cumulative session game statistics**, "
        "**theoretical quantum probabilities**, and **actual simulator measurements**."
    )

    game: QuantumGame = st.session_state["quantum_game"]
    stats = st.session_state["stats"]
    move_log = game.get_move_log()
    pending_moves = game.get_pending_moves()
    collapsed_moves = [m for m in move_log if m["status"] == "collapsed"]
    qc = game.quantum_engine.get_quantum_circuit()
    ops = dict(qc.count_ops())

    # Aggregate gate usage across active + collapsed moves
    total_h = sum(1 for m in move_log if m["kind"] == "quantum")
    total_cx = total_h * 2
    total_x = total_h * 2

    r1 = st.columns(5)
    with r1[0]:
        st.markdown(_metric_card("Total Moves", len(move_log) + stats["total_classical_moves"], "#f8fafc"), unsafe_allow_html=True)
    with r1[1]:
        st.markdown(_metric_card("Pending Quantum", len(pending_moves), "#22d3ee"), unsafe_allow_html=True)
    with r1[2]:
        st.markdown(_metric_card("Collapsed Moves", len(collapsed_moves), "#c084fc"), unsafe_allow_html=True)
    with r1[3]:
        st.markdown(_metric_card("Collapse Events", stats["total_collapses"], "#a855f7"), unsafe_allow_html=True)
    with r1[4]:
        st.markdown(_metric_card("Cycles Detected", stats["total_cycles_detected"], "#fb7185"), unsafe_allow_html=True)

    r2 = st.columns(5)
    with r2[0]:
        st.markdown(_metric_card("Player X Wins", stats["x_wins"], "#38bdf8"), unsafe_allow_html=True)
    with r2[1]:
        st.markdown(_metric_card("Player O Wins", stats["o_wins"], "#fb7185"), unsafe_allow_html=True)
    with r2[2]:
        st.markdown(_metric_card("Draws", stats["draws"], "#fbbf24"), unsafe_allow_html=True)
    with r2[3]:
        st.markdown(_metric_card("Rejected Attempts", stats["total_rejected_attempts"], "#f59e0b"), unsafe_allow_html=True)
    with r2[4]:
        st.markdown(_metric_card("Active Circuit Depth", qc.depth(), "#34d399"), unsafe_allow_html=True)

    c1, c2 = st.columns(2, gap="large")
    with c1:
        fig_out = plot_analytics_bar_chart(
            ["Player X Wins", "Player O Wins", "Draws"],
            [stats["x_wins"], stats["o_wins"], stats["draws"]],
            ["#38bdf8", "#fb7185", "#fbbf24"],
            title="Game Outcomes (Session Statistics)",
            ylabel="Games",
            dark_mode=True,
        )
        st.image(figure_to_png_bytes(fig_out), width="stretch")
    with c2:
        fig_gates = plot_analytics_bar_chart(
            ["Hadamard (H)", "CNOT (CX)", "Pauli-X (X)"],
            [total_h, total_cx, total_x],
            ["#a855f7", "#22d3ee", "#38bdf8"],
            title="Cumulative Quantum Gate Usage (Current Game)",
            ylabel="Gates Applied",
            dark_mode=True,
        )
        st.image(figure_to_png_bytes(fig_gates), width="stretch")

    st.markdown("### Active Theoretical Probabilities vs. Collapse Log")
    if pending_moves:
        st.caption("**Theoretical** exact `Statevector` distribution over active pending moves' ancilla states (not sampled counts).")
        if len(pending_moves) <= 6:
            anc_probs = game.quantum_engine.get_probabilities(target="ancilla", decimals=4)
            trimmed_probs: Dict[str, float] = {}
            for bits, p in anc_probs.items():
                short = "".join(
                    QuantumEngine.get_qubit_bit(bits, m["ancilla_qubit"])
                    for m in reversed(pending_moves)
                )
                trimmed_probs[short] = trimmed_probs.get(short, 0.0) + p
            fig_ap = plot_probability_distribution(
                trimmed_probs,
                title="Active Ancilla Probabilities (Exact Statevector)",
                xlabel="Pending Move Ancilla Bits (MSB → LSB)",
                top_n=12,
                dark_mode=True,
            )
            st.image(figure_to_png_bytes(fig_ap), width="stretch")
        else:
            st.info(f"{len(pending_moves)} pending moves active — showing summary only to keep chart readable.")
    else:
        st.caption("No active pending quantum moves right now. Play a Quantum Mode move to inspect live probabilities.")

    st.markdown("### Collapse Event History")
    collapses = game.get_collapse_history()
    if collapses:
        summary_rows = [
            {
                "Event #": ev["collapse_index"],
                "Cycle Type": ev["cycle_type"],
                "Cycle Cells": str(ev["cycle_cells"]),
                "Component Moves": str(ev["component_moves"]),
                "Method": ev["method"],
                "Measured Bits": ev["measured_bitstring"],
                "Rejected Attempts": ev["rejected_attempts"],
            }
            for ev in collapses
        ]
        st.dataframe(summary_rows, width="stretch", hide_index=True)
    else:
        st.caption("No collapse events have occurred in the current quantum match yet.")


# ------------------------------------------------------------------
# Page 5: How to Play
# ------------------------------------------------------------------

def _render_how_to_play_page() -> None:
    st.markdown("## 📖 How to Play Q-Tac-Toe")

    col1, col2 = st.columns([1.25, 1.0], gap="large")
    with col1:
        st.markdown(
            """
            <div class="qt-card">
                <div class="qt-card-title">1. Classical vs. Quantum Tic-Tac-Toe</div>
                <p class="qt-card-text">
                    In <strong>Classical Mode</strong>, each player places one permanent mark per turn
                    until someone completes three-in-a-row or all nine cells fill.<br/><br/>
                    In <strong>Quantum Mode</strong>, each turn you select <strong>two different empty cells</strong>.
                    Your move exists in a 50/50 quantum superposition between those two cells until a
                    dependency cycle forces a measurement collapse!
                </p>
            </div>
            <div class="qt-card">
                <div class="qt-card-title">2. Pending Quantum Marks &amp; Move IDs</div>
                <p class="qt-card-text">
                    Pending moves appear as small labels like <code>X1</code>, <code>O2</code>, <code>X3</code>.
                    Multiple pending marks can share the same cell — permanently collapsed cells cannot be selected again.
                </p>
            </div>
            <div class="qt-card">
                <div class="qt-card-title">3. Dependency Graph &amp; Cycles</div>
                <p class="qt-card-text">
                    Each pending quantum move connects its two cells with an edge in a 9-node NetworkX graph.
                    Sharing a single cell does <strong>not</strong> collapse the board. Collapse triggers only when
                    moves form a closed <strong>cycle</strong> — either a <strong>2-edge parallel cycle</strong>
                    or a <strong>3+ cell loop</strong>.
                </p>
            </div>
            <div class="qt-card">
                <div class="qt-card-title">4. Qiskit Measurement &amp; Collision-Free Collapse</div>
                <p class="qt-card-text">
                    When a cycle closes, Qiskit's <code>StatevectorSampler</code> measures the ancilla qubits of
                    every move in the affected connected component (including attached branches).
                    Outcome <code>1</code> selects <code>cell_a</code>; outcome <code>0</code> selects <code>cell_b</code>.
                    To keep one mark per cell, the engine applies a documented <strong>hybrid quantum-classical rule</strong>:
                    bounded rejection sampling with a normalized Qiskit <code>Statevector</code> fallback over feasible collision-free outcomes.
                </p>
            </div>
            <div class="qt-card">
                <div class="qt-card-title">5. Winners, Simultaneous Wins &amp; Final Cell</div>
                <p class="qt-card-text">
                    Three permanent matching marks in a row, column, or diagonal win. If both players win during
                    the same collapse, the line with the <strong>earliest latest move ID</strong> wins (tie → draw).
                    When only one empty cell remains, the active player places a final deterministic classical mark.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col2:
        st.markdown("#### Visual Example: 3-Move Cycle")
        st.image(_cached_example_cycle_png(), width="stretch")
        st.markdown(
            """
            <div class="qt-card">
                <div class="qt-card-title">Step-by-Step Walkthrough</div>
                <p class="qt-card-text">
                    1. <strong>M1 (X)</strong>: chooses cells <code>0</code> and <code>1</code> → no cycle.<br/>
                    2. <strong>M2 (O)</strong>: chooses cells <code>1</code> and <code>2</code> → shares cell 1, still no cycle.<br/>
                    3. <strong>M3 (X)</strong>: chooses cells <code>2</code> and <code>0</code> → <strong>closes cycle [0, 1, 2]!</strong><br/>
                    4. Qiskit measures the component → all 3 moves collapse onto 3 distinct permanent cells.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ------------------------------------------------------------------
# Page 6: About Project
# ------------------------------------------------------------------

def _render_about_page() -> None:
    st.markdown("## ℹ️ About Q-Tac-Toe")
    st.info(
        "**Simulator Notice:** All quantum circuits and measurements in Q-Tac-Toe execute on Qiskit's "
        "classical `StatevectorSampler` / `Statevector` simulator — **not** on physical quantum hardware. "
        "The simulator accurately reproduces ideal quantum probabilities without physical noise or decoherence."
    )

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown(
            """
            <div class="qt-card">
                <div class="qt-card-title">Project Overview</div>
                <p class="qt-card-text">
                    <strong>Project Name:</strong> Q-Tac-Toe — Quantum Tic-Tac-Toe<br/>
                    <strong>Category:</strong> Quantum Computing<br/>
                    <strong>Difficulty Level:</strong> Intermediate<br/><br/>
                    <strong>Problem Statement:</strong> Quantum concepts such as superposition,
                    entanglement, and projective measurement are often abstract to learn purely
                    from equations. Q-Tac-Toe turns them into an intuitive, playable strategy game
                    backed by real Qiskit 2.x circuits.
                </p>
            </div>
            <div class="qt-card">
                <div class="qt-card-title">Objectives &amp; Quantum Concepts</div>
                <p class="qt-card-text">
                    • Construct real multi-qubit circuits with <code>H</code>, <code>CNOT</code>, and <code>X</code> gates.<br/>
                    • Allocate per-move ancilla qubits to preserve ownership beyond board-qubit parity.<br/>
                    • Track logical dependencies &amp; cycles using a NetworkX <code>MultiGraph</code>.<br/>
                    • Perform collision-free hybrid measurement collapse via <code>StatevectorSampler</code>.<br/>
                    • Offer an interactive Quantum Lab and live game analytics dashboard.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            """
            <div class="qt-card">
                <div class="qt-card-title">System Architecture</div>
                <p class="qt-card-text">
                    • <code>game_logic.py</code> — Classical 3×3 rules &amp; board engine.<br/>
                    • <code>quantum_engine.py</code> — Qiskit 2.x circuits, ancillas &amp; simulation.<br/>
                    • <code>graph_engine.py</code> — NetworkX <code>MultiGraph</code> cycle detection.<br/>
                    • <code>quantum_game.py</code> — Synchronized collapse &amp; endgame orchestrator.<br/>
                    • <code>visualization.py</code> — Matplotlib circuit, graph, board &amp; chart renderers.<br/>
                    • <code>app.py</code> — Responsive Streamlit dashboard &amp; Quantum Lab.
                </p>
            </div>
            <div class="qt-card">
                <div class="qt-card-title">Limitations, Future Work &amp; Acknowledgements</div>
                <p class="qt-card-text">
                    <strong>Limitations:</strong> Ideal noise-free CPU simulation; collision-free post-selection
                    is a hybrid game rule rather than automatic physical post-selection.<br/><br/>
                    <strong>Future Enhancements:</strong> AI opponent (minimax/heuristic), noisy Aer backend
                    simulation, online multiplayer, and optional IBM Quantum hardware execution.<br/><br/>
                    <strong>Acknowledgements:</strong> Inspired by Allan Goff's Quantum Tic-Tac-Toe. Built with
                    Qiskit 2.x, Qiskit Aer, NetworkX, Streamlit, NumPy, Matplotlib, <code>pylatexenc</code>, and Pytest.
                    Architecture, testing, and UI developed with assistance from Antigravity (Google DeepMind).
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ------------------------------------------------------------------
# Main Router
# ------------------------------------------------------------------

def main() -> None:
    page = _render_sidebar()
    if page == "Home":
        _render_home_page()
    elif page == "Play Game":
        _render_play_game_page()
    elif page == "Quantum Lab":
        _render_quantum_lab_page()
    elif page == "Game Analytics":
        _render_analytics_page()
    elif page == "How to Play":
        _render_how_to_play_page()
    elif page == "About Project":
        _render_about_page()


if __name__ == "__main__":
    main()
