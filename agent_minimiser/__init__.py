"""Coldcoffee / Agent Minimiser — a deterministic, statically validated
execution VM for agent-authored workflows.

Public API:
- ``AgentAPI``: build, validate, execute, patch, and compose IR programs.
- ``Engine`` / ``validate_program`` / ``REGISTRY``: the core VM.
- ``ORDER_PROGRAM``: reference order-processing IR program.
- ``explain`` / ``render_graph_text``: semantic debugger views.
"""

from .engine import Engine, ExecutionResult
from .ir import CALL_OP, IR_VERSIONS, validate_program
from .primitives import REGISTRY, list_primitives

__version__ = "0.2.0"

from .agent_api import AgentAPI
from .debugger import explain, render_graph_text
from .demo_order import ORDER_PROGRAM, build_order_program, SAMPLE_INPUTS

__all__ = [
    "Engine",
    "ExecutionResult",
    "validate_program",
    "CALL_OP",
    "IR_VERSIONS",
    "REGISTRY",
    "list_primitives",
    "AgentAPI",
    "explain",
    "render_graph_text",
    "ORDER_PROGRAM",
    "build_order_program",
    "SAMPLE_INPUTS",
    "__version__",
]
