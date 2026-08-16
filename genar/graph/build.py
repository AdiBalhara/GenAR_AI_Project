"""
LangGraph StateGraph wiring.

Pipeline shape:
  ingest → analyze → assemble_evidence
    → [for each section] generate_section → validate_grounding
  → human_review (interrupt)
  → render

Sections are generated sequentially in v0 (simple, auditable).
The Send() fan-out pattern is noted in Architecture.md as the v1 upgrade path.
"""

from __future__ import annotations

import logging
import os

from langgraph.graph import END, StateGraph

try:
    from langgraph.checkpoint.sqlite import SqliteSaver
except ImportError:
    # Older langgraph versions
    from langgraph.checkpoint.sqlite import SqliteSaver  # type: ignore

from genar.evidence import load_report_config
from genar.graph.nodes import (
    analyze_node,
    assemble_evidence_node,
    generate_section_node,
    human_review_node,
    ingest_node,
    render_node,
    validate_grounding_node,
)
from genar.graph.state import GraphState

logger = logging.getLogger(__name__)

DB_PATH = os.environ.get("DATABASE_URL", "sqlite:///./genar.db").replace("sqlite:///", "")


def build_graph(report_type: str = "pader") -> tuple:
    """
    Build and compile the LangGraph StateGraph.

    Returns (compiled_graph, checkpointer) so the caller can pass
    thread_id config for state persistence and resume after interrupt.
    """
    # Load config to know the section list
    config = load_report_config(report_type)
    section_keys = [s.key for s in config.sections]

    # Build graph
    builder = StateGraph(GraphState)

    # --- Fixed nodes ---
    builder.add_node("ingest", ingest_node)
    builder.add_node("analyze", analyze_node)
    builder.add_node("assemble_evidence", assemble_evidence_node)
    builder.add_node("human_review", human_review_node)
    builder.add_node("render", render_node)

    # --- Per-section nodes (generate + validate, sequential) ---
    for key in section_keys:
        # Create closures that capture the section key
        def make_gen_node(k: str):
            def gen_node(state: GraphState) -> GraphState:
                return generate_section_node(state, k)
            gen_node.__name__ = f"generate_{k}"
            return gen_node

        def make_val_node(k: str):
            def val_node(state: GraphState) -> GraphState:
                return validate_grounding_node(state, k)
            val_node.__name__ = f"validate_{k}"
            return val_node

        builder.add_node(f"generate_{key}", make_gen_node(key))
        builder.add_node(f"validate_{key}", make_val_node(key))

    # --- Edges ---
    builder.set_entry_point("ingest")

    # Fail fast if ingest fails
    def route_after_ingest(state: GraphState) -> str:
        return "END" if state.get("status") == "failed" else "analyze"

    builder.add_conditional_edges("ingest", route_after_ingest, {"END": END, "analyze": "analyze"})
    builder.add_edge("analyze", "assemble_evidence")

    # Chain section generation sequentially
    prev_node = "assemble_evidence"
    for key in section_keys:
        builder.add_edge(prev_node, f"generate_{key}")
        builder.add_edge(f"generate_{key}", f"validate_{key}")
        prev_node = f"validate_{key}"

    # After all sections: human review
    builder.add_edge(prev_node, "human_review")

    # After review: render
    builder.add_edge("human_review", "render")
    builder.add_edge("render", END)

    # Compile with MemorySaver (or SqliteSaver) checkpointer for graph state persistence
    from langgraph.checkpoint.memory import MemorySaver
    checkpointer = MemorySaver()

    compiled = builder.compile(checkpointer=checkpointer, interrupt_before=["human_review"])


    logger.info("Graph compiled with %d section nodes", len(section_keys))
    return compiled, checkpointer



def get_graph(report_type: str = "pader"):
    """Get or build the compiled graph (cached per process)."""
    return build_graph(report_type)
