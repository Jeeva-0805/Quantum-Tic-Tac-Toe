"""Visualization helpers for Q-Tac-Toe quantum circuits and simulation results.

Phase 3 & 4 provide:
- Text rendering of Qiskit quantum circuits.
- Matplotlib circuit diagram rendering (via Qiskit + pylatexenc).
- Measurement count histograms and theoretical probability bar charts.
- 3x3 entanglement dependency graph visualization with parallel edges,
  player coloring (X=blue, O=red), purple cycle highlighting, and full
  affected-component shading.
- Helpers to save rendered figures into ``screenshots/``.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple, Union

import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, Patch
import networkx as nx
from qiskit import QuantumCircuit

DEFAULT_OUTPUT_DIR = Path("screenshots")

# Fixed 3x3 layout matching cell indices 0..8 from top-left to bottom-right
BOARD_NODE_POSITIONS: Dict[int, Tuple[float, float]] = {
    0: (0.0, 2.0),
    1: (1.0, 2.0),
    2: (2.0, 2.0),
    3: (0.0, 1.0),
    4: (1.0, 1.0),
    5: (2.0, 1.0),
    6: (0.0, 0.0),
    7: (1.0, 0.0),
    8: (2.0, 0.0),
}

# Pairs whose straight chord passes directly through an intermediate cell center
_COLLINEAR_SKIP_PAIRS: Dict[Tuple[int, int], float] = {
    (0, 2): -0.38,  # Arc above top row
    (3, 5): -0.36,  # Arc above middle row
    (6, 8): 0.38,   # Arc below bottom row
    (0, 6): 0.38,   # Arc left of first column
    (1, 7): 0.34,   # Arc around center column
    (2, 8): -0.38,  # Arc right of last column
    (0, 8): 0.24,   # Slight arc clearing center cell 4
    (2, 6): -0.24,  # Slight arc clearing center cell 4
}


def circuit_to_text(
    circuit: QuantumCircuit,
    idle_wires: bool = False,
    fold: int = 120,
) -> str:
    """Return a text-art representation of ``circuit``."""
    return str(circuit.draw(output="text", idle_wires=idle_wires, fold=fold))


def _apply_dark_axes_style(fig: Figure, ax: plt.Axes) -> None:
    """Apply consistent Q-Tac-Toe deep-navy dark styling to a Matplotlib figure."""
    bg = "#0b1224"
    fg = "#e2e8f0"
    muted = "#94a3b8"
    grid = "#1e293b"
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    ax.tick_params(colors=muted)
    ax.xaxis.label.set_color(fg)
    ax.yaxis.label.set_color(fg)
    ax.title.set_color(fg)
    for spine in ax.spines.values():
        spine.set_color("#334155")
    ax.grid(axis="y", linestyle="--", color=grid, alpha=0.8)


def figure_to_png_bytes(fig: Figure, dpi: int = 150, close: bool = True) -> bytes:
    """Encode a Matplotlib ``Figure`` into PNG bytes and optionally close it."""
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight", facecolor=fig.get_facecolor())
    if close:
        plt.close(fig)
    buf.seek(0)
    return buf.read()


def render_circuit_figure(
    circuit: QuantumCircuit,
    idle_wires: bool = False,
    fold: int = -1,
    title: Optional[str] = None,
    dark_mode: bool = False,
) -> Figure:
    """Render ``circuit`` as a Matplotlib ``Figure`` using Qiskit's MPL drawer."""
    if dark_mode:
        style = {
            "name": "iqp-dark",
            "backgroundcolor": "#0b1224",
            "textcolor": "#e2e8f0",
            "subtextcolor": "#94a3b8",
            "linecolor": "#64748b",
            "creglinecolor": "#475569",
            "gatetextcolor": "#f8fafc",
            "gatefacecolor": "#1e293b",
            "barrierfacecolor": "#475569",
            "displaycolor": {
                "h": ("#a855f7", "#f8fafc"),
                "cx": ("#22d3ee", "#050816"),
                "x": ("#38bdf8", "#050816"),
                "measure": ("#fb7185", "#050816"),
                "initialize": ("#6366f1", "#f8fafc"),
            },
        }
        fig = circuit.draw(output="mpl", idle_wires=idle_wires, fold=fold, style=style)
        fig.patch.set_facecolor("#0b1224")
        title_color = "#f1f5f9"
    else:
        fig = circuit.draw(output="mpl", idle_wires=idle_wires, fold=fold)
        title_color = "#0f172a"

    if title:
        fig.suptitle(title, fontsize=12, fontweight="bold", y=0.98, color=title_color)
        fig.tight_layout(rect=(0, 0, 1, 0.94))
    return fig


def plot_measurement_histogram(
    counts: Dict[str, int],
    title: str = "Quantum Measurement Histogram",
    xlabel: str = "Measured State",
    ylabel: str = "Counts",
    top_n: int = 16,
    label_formatter: Optional[Callable[[str], str]] = None,
    color: str = "#2563eb",
    dark_mode: bool = False,
) -> Figure:
    """Plot a bar histogram for Qiskit measurement counts."""
    if not counts:
        raise ValueError("counts dictionary must not be empty.")

    sorted_items = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:top_n]
    raw_labels = [str(k) for k, _ in sorted_items]
    labels = [label_formatter(lbl) if label_formatter else lbl for lbl in raw_labels]
    values = [int(v) for _, v in sorted_items]
    total_shots = sum(counts.values())

    bar_color = "#22d3ee" if (dark_mode and color == "#2563eb") else color
    edge_color = "#a855f7" if dark_mode else "#1e3a8a"
    text_color = "#f1f5f9" if dark_mode else "#0f172a"

    fig, ax = plt.subplots(figsize=(max(6.5, 1.45 * len(labels) + 2.8), 4.4))
    bars = ax.bar(labels, values, color=bar_color, edgecolor=edge_color, linewidth=1.2, width=0.55)

    for bar, val in zip(bars, values):
        pct = 100.0 * val / total_shots if total_shots > 0 else 0.0
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height(),
            f"{val}\n({pct:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=8.8,
            fontweight="bold",
            color=text_color,
        )

    ax.set_title(title, fontsize=11.5, fontweight="bold", pad=14)
    ax.set_xlabel(xlabel, fontsize=9.8)
    ax.set_ylabel(ylabel, fontsize=9.8)
    ax.set_ylim(0, max(values) * 1.24 if values else 1)
    if dark_mode:
        _apply_dark_axes_style(fig, ax)
    else:
        ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)

    if len(labels) > 4:
        plt.setp(ax.get_xticklabels(), rotation=28, ha="right", fontsize=8)
    fig.tight_layout()
    return fig


def plot_probability_distribution(
    probabilities: Dict[str, float],
    title: str = "Theoretical Statevector Probabilities",
    xlabel: str = "Basis State",
    ylabel: str = "Probability",
    top_n: int = 16,
    label_formatter: Optional[Callable[[str], str]] = None,
    color: str = "#0d9488",
    dark_mode: bool = False,
) -> Figure:
    """Plot a bar chart of exact statevector probabilities."""
    if not probabilities:
        raise ValueError("probabilities dictionary must not be empty.")

    sorted_items = sorted(probabilities.items(), key=lambda item: (-item[1], item[0]))[:top_n]
    raw_labels = [str(k) for k, _ in sorted_items]
    labels = [label_formatter(lbl) if label_formatter else lbl for lbl in raw_labels]
    values = [float(v) for _, v in sorted_items]

    bar_color = "#a855f7" if (dark_mode and color == "#0d9488") else color
    edge_color = "#22d3ee" if dark_mode else "#115e59"
    text_color = "#f1f5f9" if dark_mode else "#0f172a"

    fig, ax = plt.subplots(figsize=(max(6.5, 1.45 * len(labels) + 2.8), 4.4))
    bars = ax.bar(labels, values, color=bar_color, edgecolor=edge_color, linewidth=1.2, width=0.55)

    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height(),
            f"{val:.3f}",
            ha="center",
            va="bottom",
            fontsize=8.8,
            fontweight="bold",
            color=text_color,
        )

    ax.set_title(title, fontsize=11.5, fontweight="bold", pad=14)
    ax.set_xlabel(xlabel, fontsize=9.8)
    ax.set_ylabel(ylabel, fontsize=9.8)
    ax.set_ylim(0, min(1.18, max(values) * 1.28) if values else 1.0)
    if dark_mode:
        _apply_dark_axes_style(fig, ax)
    else:
        ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)

    if len(labels) > 4:
        plt.setp(ax.get_xticklabels(), rotation=28, ha="right", fontsize=8)
    fig.tight_layout()
    return fig


def save_figure(
    fig: Figure,
    filename: str,
    output_dir: Union[str, Path] = DEFAULT_OUTPUT_DIR,
    dpi: int = 150,
    close: bool = False,
) -> Path:
    """Save a Matplotlib figure into ``output_dir`` and return the saved path."""
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    output_path = target_dir / filename
    fig.savefig(output_path, dpi=dpi, bbox_inches="tight")
    if close:
        plt.close(fig)
    return output_path


def save_circuit_diagram(
    circuit: QuantumCircuit,
    filename: str = "quantum_circuit.png",
    output_dir: Union[str, Path] = DEFAULT_OUTPUT_DIR,
    idle_wires: bool = False,
    title: Optional[str] = None,
    dpi: int = 150,
) -> Path:
    """Render and save a circuit diagram PNG into ``output_dir``."""
    fig = render_circuit_figure(circuit, idle_wires=idle_wires, title=title)
    return save_figure(fig, filename, output_dir=output_dir, dpi=dpi, close=True)


def save_measurement_histogram(
    counts: Dict[str, int],
    filename: str = "measurement_histogram.png",
    output_dir: Union[str, Path] = DEFAULT_OUTPUT_DIR,
    dpi: int = 150,
    **kwargs,
) -> Path:
    """Plot and save a measurement count histogram PNG into ``output_dir``."""
    fig = plot_measurement_histogram(counts, **kwargs)
    return save_figure(fig, filename, output_dir=output_dir, dpi=dpi, close=True)


def save_probability_distribution(
    probabilities: Dict[str, float],
    filename: str = "probability_distribution.png",
    output_dir: Union[str, Path] = DEFAULT_OUTPUT_DIR,
    dpi: int = 150,
    **kwargs,
) -> Path:
    """Plot and save a probability distribution PNG into ``output_dir``."""
    fig = plot_probability_distribution(probabilities, **kwargs)
    return save_figure(fig, filename, output_dir=output_dir, dpi=dpi, close=True)


def _compute_edge_radii(pair: Tuple[int, int], count: int) -> List[float]:
    """Compute curve radii so parallel and collinear-skip edges never overlap."""
    base_rad = _COLLINEAR_SKIP_PAIRS.get(pair, 0.0)
    if count == 1:
        return [base_rad]

    step = 0.28
    offsets = [(idx - (count - 1) / 2.0) * step for idx in range(count)]
    # Avoid placing a parallel edge directly across a collinear intermediate node
    if base_rad != 0.0:
        return [base_rad + off for off in offsets]
    return offsets


def _quadratic_arc_midpoint(
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    rad: float,
) -> Tuple[float, float]:
    """Compute the midpoint along Matplotlib's ``arc3,rad=...`` quadratic Bezier."""
    x0, y0 = p0
    x1, y1 = p1
    mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    dx, dy = x1 - x0, y1 - y0
    # Matches Matplotlib ConnectionStyle.Arc3: control point is m + rad * (dy, -dx)
    ctrl_x = mx + rad * dy
    ctrl_y = my - rad * dx
    return (0.25 * x0 + 0.5 * ctrl_x + 0.25 * x1, 0.25 * y0 + 0.5 * ctrl_y + 0.25 * y1)


def plot_entanglement_graph(
    graph: nx.MultiGraph,
    title: str = "Q-Tac-Toe Entanglement Dependency Graph",
    cycle_cells: Optional[Iterable[int]] = None,
    cycle_moves: Optional[Iterable[int]] = None,
    component_cells: Optional[Iterable[int]] = None,
    classical_cells: Optional[Iterable[int]] = None,
    figsize: Tuple[float, float] = (7.2, 6.4),
    dark_mode: bool = False,
) -> Figure:
    """Render a 3x3 NetworkX MultiGraph of quantum move dependencies.

    Visual encoding:
    - Player X edges: blue (``#2563eb`` light / ``#38bdf8`` dark).
    - Player O edges: red/pink (``#dc2626`` light / ``#fb7185`` dark).
    - Cycle edges & cycle cells: purple.
    - Non-cycle affected connected-component cells/edges: highlighted in amber.
    - Parallel moves between the same pair of cells are drawn as separate arcs.
    """
    cycle_cell_set = set(cycle_cells or [])
    cycle_move_set = set(cycle_moves or [])
    component_cell_set = set(component_cells or [])
    classical_cell_set = set(classical_cells or [])

    bg = "#0b1224" if dark_mode else "#ffffff"
    x_color = "#38bdf8" if dark_mode else "#2563eb"
    o_color = "#fb7185" if dark_mode else "#dc2626"
    cycle_color = "#c084fc" if dark_mode else "#7e22ce"
    cycle_fill = "#3b0764" if dark_mode else "#e9d5ff"
    cycle_text = "#f3e8ff" if dark_mode else "#3b0764"
    branch_fill = "#451a03" if dark_mode else "#fef3c7"
    branch_edge = "#f59e0b" if dark_mode else "#d97706"
    branch_text = "#fde68a" if dark_mode else "#78350f"
    class_fill = "#1e293b" if dark_mode else "#cbd5e1"
    class_edge = "#64748b" if dark_mode else "#334155"
    class_text = "#e2e8f0" if dark_mode else "#0f172a"
    idle_fill = "#0f172a" if dark_mode else "#f1f5f9"
    idle_edge = "#475569"
    idle_text = "#e2e8f0" if dark_mode else "#0f172a"
    title_color = "#f1f5f9" if dark_mode else "#0f172a"
    note_color = "#94a3b8" if dark_mode else "#475569"
    badge_bg = "#111827" if dark_mode else "#ffffff"
    badge_cycle_bg = "#2e1065" if dark_mode else "#faf5ff"

    fig, ax = plt.subplots(figsize=figsize)
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)

    # Group edges by canonical unordered pair (min(u, v), max(u, v))
    edges_by_pair: Dict[Tuple[int, int], List[Tuple[int, Dict]]] = {}
    for u, v, key, data in graph.edges(keys=True, data=True):
        pair = (min(u, v), max(u, v))
        edges_by_pair.setdefault(pair, []).append((int(key), dict(data)))

    for pair, edge_list in sorted(edges_by_pair.items()):
        edge_list.sort(key=lambda item: item[0])
        u, v = pair
        p0 = BOARD_NODE_POSITIONS[u]
        p1 = BOARD_NODE_POSITIONS[v]
        radii = _compute_edge_radii(pair, len(edge_list))

        for (move_id, data), rad in zip(edge_list, radii):
            player = data.get("player", "?")
            in_cycle = move_id in cycle_move_set
            in_component = (
                bool(component_cell_set)
                and u in component_cell_set
                and v in component_cell_set
            )

            if in_cycle:
                edge_color = cycle_color
                linewidth = 3.2
                linestyle = "-"
                zorder = 4
            elif in_component:
                edge_color = x_color if player == "X" else o_color
                linewidth = 2.6
                linestyle = "--"
                zorder = 3
            else:
                edge_color = x_color if player == "X" else o_color
                linewidth = 2.2
                linestyle = "-"
                zorder = 2

            arrow = FancyArrowPatch(
                p0,
                p1,
                connectionstyle=f"arc3,rad={rad}",
                arrowstyle="-",
                color=edge_color,
                linewidth=linewidth,
                linestyle=linestyle,
                shrinkA=22,
                shrinkB=22,
                zorder=zorder,
            )
            ax.add_patch(arrow)

            # Label midpoint with unique move ID and player owner
            lx, ly = _quadratic_arc_midpoint(p0, p1, rad)
            label_text = f"M{move_id}({player})"
            ax.text(
                lx,
                ly,
                label_text,
                fontsize=8.5,
                fontweight="bold",
                color=edge_color,
                ha="center",
                va="center",
                zorder=5,
                bbox={
                    "boxstyle": "round,pad=0.22",
                    "facecolor": badge_cycle_bg if in_cycle else badge_bg,
                    "edgecolor": edge_color,
                    "linewidth": 0.9,
                    "alpha": 0.95,
                },
            )

    # Draw all 9 board nodes in fixed 3x3 grid
    for cell_idx, (x, y) in BOARD_NODE_POSITIONS.items():
        if cell_idx in cycle_cell_set:
            facecolor, edgecolor, linewidth, text_color = (
                cycle_fill,
                cycle_color,
                2.8,
                cycle_text,
            )
        elif cell_idx in component_cell_set:
            facecolor, edgecolor, linewidth, text_color = (
                branch_fill,
                branch_edge,
                2.4,
                branch_text,
            )
        elif cell_idx in classical_cell_set:
            facecolor, edgecolor, linewidth, text_color = (
                class_fill,
                class_edge,
                2.2,
                class_text,
            )
        else:
            facecolor, edgecolor, linewidth, text_color = (
                idle_fill,
                idle_edge,
                1.8,
                idle_text,
            )

        ax.scatter(
            [x],
            [y],
            s=1150,
            c=facecolor,
            edgecolors=edgecolor,
            linewidths=linewidth,
            zorder=6,
        )
        node_label = f"{cell_idx}*" if cell_idx in classical_cell_set else str(cell_idx)
        ax.text(
            x,
            y,
            node_label,
            fontsize=12,
            fontweight="bold",
            color=text_color,
            ha="center",
            va="center",
            zorder=7,
        )

    ax.set_xlim(-0.55, 2.55)
    ax.set_ylim(-0.55, 2.65)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(title, fontsize=12, fontweight="bold", pad=12, color=title_color)

    legend_handles = [
        Line2D([0], [0], color=x_color, lw=2.4, label="Player X move"),
        Line2D([0], [0], color=o_color, lw=2.4, label="Player O move"),
        Line2D([0], [0], color=cycle_color, lw=3.2, label="Cycle edge"),
        Line2D([0], [0], color=note_color, lw=2.2, ls="--", label="Component branch"),
        Patch(facecolor=cycle_fill, edgecolor=cycle_color, lw=1.8, label="Cycle cell"),
        Patch(facecolor=branch_fill, edgecolor=branch_edge, lw=1.8, label="Affected branch cell"),
    ]
    leg = ax.legend(
        handles=legend_handles,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.01),
        ncol=3,
        frameon=True,
        fontsize=8.2,
    )
    if dark_mode:
        leg.get_frame().set_facecolor("#0f172a")
        leg.get_frame().set_edgecolor("#334155")
        for text in leg.get_texts():
            text.set_color("#e2e8f0")

    fig.text(
        0.5,
        0.01,
        "Note: Tracks logical move dependencies; does not independently prove physical quantum entanglement.",
        ha="center",
        va="bottom",
        fontsize=7.6,
        style="italic",
        color=note_color,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.98))
    return fig


def save_entanglement_graph(
    graph: nx.MultiGraph,
    filename: str = "entanglement_graph.png",
    output_dir: Union[str, Path] = DEFAULT_OUTPUT_DIR,
    dpi: int = 150,
    **kwargs,
) -> Path:
    """Plot and save an entanglement dependency graph PNG into ``output_dir``."""
    fig = plot_entanglement_graph(graph, **kwargs)
    return save_figure(fig, filename, output_dir=output_dir, dpi=dpi, close=True)


def plot_classical_board(
    board: Sequence[str],
    title: str = "Classical Board After Collapse",
    winning_line: Optional[Sequence[int]] = None,
    cell_move_ids: Optional[Dict[int, int]] = None,
    pending_marks: Optional[Dict[int, List[str]]] = None,
    figsize: Tuple[float, float] = (5.4, 5.6),
    dark_mode: bool = False,
) -> Figure:
    """Render a clean 3x3 Tic-Tac-Toe board showing classical and optional pending marks."""
    if len(board) != 9:
        raise ValueError("board must contain exactly 9 entries.")

    win_set = set(winning_line or [])
    move_ids = cell_move_ids or {}
    pending = pending_marks or {}

    bg = "#0b1224" if dark_mode else "#f8fafc"
    title_color = "#f1f5f9" if dark_mode else "#0f172a"
    idx_color = "#64748b"
    sub_color = "#cbd5e1" if dark_mode else "#334155"

    fig, ax = plt.subplots(figsize=figsize)
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)

    for idx in range(9):
        row = idx // 3
        col = idx % 3
        x = col
        y = 2 - row

        if idx in win_set:
            facecolor = "#052e16" if dark_mode else "#dcfce7"
            edgecolor = "#22c55e" if dark_mode else "#15803d"
        elif board[idx] == "X":
            facecolor = "#0c1f3d" if dark_mode else "#eff6ff"
            edgecolor = "#38bdf8" if dark_mode else "#2563eb"
        elif board[idx] == "O":
            facecolor = "#3b0a1c" if dark_mode else "#fef2f2"
            edgecolor = "#fb7185" if dark_mode else "#dc2626"
        else:
            facecolor = "#0f172a" if dark_mode else "#ffffff"
            edgecolor = "#334155" if dark_mode else "#94a3b8"

        rect = plt.Rectangle(
            (x + 0.04, y + 0.04),
            0.92,
            0.92,
            facecolor=facecolor,
            edgecolor=edgecolor,
            linewidth=2.4 if idx in win_set else 1.8,
        )
        ax.add_patch(rect)

        ax.text(
            x + 0.12,
            y + 0.86,
            str(idx),
            fontsize=8.5,
            color=idx_color,
            ha="left",
            va="top",
            fontweight="bold",
        )

        mark = board[idx]
        if mark in ("X", "O"):
            color = (
                ("#38bdf8" if dark_mode else "#1d4ed8")
                if mark == "X"
                else ("#fb7185" if dark_mode else "#b91c1c")
            )
            ax.text(
                x + 0.5,
                y + 0.52,
                mark,
                fontsize=34,
                fontweight="bold",
                color=color,
                ha="center",
                va="center",
            )
            if idx in move_ids:
                ax.text(
                    x + 0.5,
                    y + 0.18,
                    f"M{move_ids[idx]}",
                    fontsize=9,
                    fontweight="bold",
                    color=sub_color,
                    ha="center",
                    va="center",
                )
        elif pending.get(idx):
            text = "\n".join(pending[idx])
            ax.text(
                x + 0.5,
                y + 0.48,
                text,
                fontsize=9.5,
                color=sub_color,
                ha="center",
                va="center",
            )

    ax.set_xlim(0, 3)
    ax.set_ylim(0, 3)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(title, fontsize=12, fontweight="bold", pad=12, color=title_color)
    fig.tight_layout()
    return fig


def plot_analytics_bar_chart(
    labels: Sequence[str],
    values: Sequence[float],
    colors: Sequence[str],
    title: str,
    ylabel: str = "Count",
    dark_mode: bool = True,
) -> Figure:
    """Plot a styled bar chart for Game Analytics metrics."""
    fig, ax = plt.subplots(figsize=(5.6, 3.4))
    bars = ax.bar(labels, values, color=colors, width=0.52, edgecolor="#334155")
    text_color = "#f1f5f9" if dark_mode else "#0f172a"
    max_val = max(values) if values else 0
    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height(),
            f"{int(val)}" if float(val).is_integer() else f"{val:.2f}",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
            color=text_color,
        )
    ax.set_title(title, fontsize=11, fontweight="bold", pad=10)
    ax.set_ylabel(ylabel, fontsize=9.5)
    ax.set_ylim(0, max(1.0, max_val * 1.28))
    if dark_mode:
        _apply_dark_axes_style(fig, ax)
    ax.set_axisbelow(True)
    fig.tight_layout()
    return fig


def save_classical_board(
    board: Sequence[str],
    filename: str = "classical_board.png",
    output_dir: Union[str, Path] = DEFAULT_OUTPUT_DIR,
    dpi: int = 150,
    **kwargs,
) -> Path:
    """Plot and save a classical board PNG into ``output_dir``."""
    fig = plot_classical_board(board, **kwargs)
    return save_figure(fig, filename, output_dir=output_dir, dpi=dpi, close=True)
