"""
LlamaIndex Workflow definitions used only to generate HTML flow diagrams.

The visualization follows the same algorithm as
``llama_index.core.workflow.drawing.draw_all_possible_flows`` (PyVis ``Network``),
but that helper looks for ``__step_config`` while the ``workflows`` package stores
metadata on ``_step_config``, so the stock function renders an empty graph. This
module duplicates the drawing logic with the correct attribute name.

Run (from project root):

    uv sync
    uv run python llamaindex_workflow_graphs.py

Outputs:
    rag_workflow.html           — full pipeline: all chat + retrieval events
    rag_router_workflow.html    — RouterQueryEngine (semantic vs structured)
"""

from __future__ import annotations

from pathlib import Path

from typing import Optional

from llama_index.core.workflow import (
    Event,
    StartEvent,
    StopEvent,
    Workflow,
    step,
)
from llama_index.core.workflow.decorators import StepConfig
from llama_index.core.workflow.utils import get_steps_from_class, get_steps_from_instance

from events import (
    AnswerEvent,
    FilteredNodesEvent,
    NoResultsEvent,
    RetrieveEvent,
    RetrievedNodesEvent,
    RouterEvent,
    StructuredAnswerEvent,
)
from workflow.chat_events import (
    EmptyInput,
    FiltersBuilt,
    IndexNotReady,
    IndexReady,
    InputAccepted,
    RagFailed,
    RagSucceeded,
    WorkflowEvent,
)


def draw_all_possible_flows(workflow: type[Workflow] | Workflow, filename: str, notebook: bool = False) -> None:
    """
    Same behavior as ``llama_index.core.workflow.drawing.draw_all_possible_flows``,
    but reads ``_step_config`` (workflows package) instead of ``__step_config``,
    which the stock implementation looks for and therefore draws an empty graph.
    """
    from pyvis.network import Network

    net = Network(directed=True, height="1100px", width="100%")

    net.add_node(
        StopEvent.__name__,
        label=StopEvent.__name__,
        color="#FFA07A",
        shape="ellipse",
    )
    net.add_node("_done", label="_done", color="#ADD8E6", shape="box")
    net.add_edge(StopEvent.__name__, "_done")

    steps = get_steps_from_class(workflow)
    if not steps:
        steps = get_steps_from_instance(workflow)

    step_config: Optional[StepConfig] = None
    for step_name, step_func in steps.items():
        step_config = getattr(step_func, "_step_config", None)
        if step_config is None:
            continue

        net.add_node(step_name, label=step_name, color="#ADD8E6", shape="box")

        for event_type in step_config.accepted_events:
            net.add_node(
                event_type.__name__,
                label=event_type.__name__,
                color="#90EE90" if event_type != StartEvent else "#E27AFF",
                shape="ellipse",
            )

        for return_type in step_config.return_types:
            if return_type is not type(None) and return_type.__name__ not in net.get_nodes():
                net.add_node(
                    return_type.__name__,
                    label=return_type.__name__,
                    color="#90EE90",
                    shape="ellipse",
                )

    for step_name, step_func in steps.items():
        step_config = getattr(step_func, "_step_config", None)
        if step_config is None:
            continue

        for return_type in step_config.return_types:
            if return_type is not type(None):
                net.add_edge(step_name, return_type.__name__)

        for event_type in step_config.accepted_events:
            net.add_edge(event_type.__name__, step_name)

    net.show(filename, notebook=notebook)


# ── Full chat + RAG pipeline workflow ───────────────────────────────────────


class ChatRagWorkflow(Workflow):
    """
    Complete event graph: chat runner (validate → index → filters) →
    RAG retrieval pipeline (router → retrieve → filter → answer → result).

    Uses the real event classes from events.py and workflow/chat_events.py so
    every event name in the architecture appears in the rendered diagram.
    """

    # ── Chat-runner steps ──────────────────────────────────────────────────

    @step
    async def validate_input(self, ev: StartEvent) -> InputAccepted | EmptyInput:
        return InputAccepted()

    @step
    async def check_index(self, ev: InputAccepted) -> IndexReady | IndexNotReady:
        return IndexReady()

    @step
    async def build_filters(self, ev: IndexReady) -> FiltersBuilt:
        return FiltersBuilt()

    # ── RAG retrieval / routing steps ──────────────────────────────────────

    @step
    async def route_query(self, ev: FiltersBuilt) -> RouterEvent:
        return RouterEvent()

    @step
    async def retrieve(self, ev: RouterEvent) -> RetrieveEvent:
        return RetrieveEvent()

    @step
    async def load_nodes(self, ev: RetrieveEvent) -> RetrievedNodesEvent:
        return RetrievedNodesEvent(nodes=[])

    @step
    async def filter_nodes(self, ev: RetrievedNodesEvent) -> FilteredNodesEvent | NoResultsEvent:
        return FilteredNodesEvent(nodes=[])

    @step
    async def generate_answer(self, ev: FilteredNodesEvent) -> AnswerEvent | StructuredAnswerEvent:
        return AnswerEvent(answer="")

    # ── Result aggregation ─────────────────────────────────────────────────

    @step
    async def wrap_answer(self, ev: AnswerEvent | StructuredAnswerEvent) -> RagSucceeded:
        return RagSucceeded(answer="", source_nodes=[])

    @step
    async def wrap_no_results(self, ev: NoResultsEvent) -> RagFailed:
        return RagFailed(error_message="")

    @step
    async def on_workflow_event(self, ev: WorkflowEvent) -> StopEvent:
        """Terminal handler: catches any WorkflowEvent subclass not handled above."""
        return StopEvent(result=None)

    # ── Early-exit steps ───────────────────────────────────────────────────

    @step
    async def stop_empty(self, ev: EmptyInput) -> StopEvent:
        return StopEvent(result=None)

    @step
    async def stop_index_not_ready(self, ev: IndexNotReady) -> StopEvent:
        return StopEvent(result=None)


# ── RouterQueryEngine branch workflow ────────────────────────────────────────


class RouterRagWorkflow(Workflow):
    """Conceptual graph for ``RouterQueryEngine``: router selects semantic or structured path."""

    @step
    async def condense_question(self, ev: StartEvent) -> RouterEvent:
        return RouterEvent()

    @step
    async def semantic_vector_search(self, ev: RouterEvent) -> AnswerEvent:
        return AnswerEvent(answer="")

    @step
    async def structured_item_query(self, ev: RouterEvent) -> StructuredAnswerEvent:
        return StructuredAnswerEvent(answer="")

    @step
    async def finish_semantic(self, ev: AnswerEvent) -> StopEvent:
        return StopEvent(result=None)

    @step
    async def finish_structured(self, ev: StructuredAnswerEvent) -> StopEvent:
        return StopEvent(result=None)


def main() -> None:
    """
    Pass the Workflow **class** (not an instance) so ``get_steps_from_class``
    discovers ``@step`` methods; otherwise the diagram is empty except StopEvent.
    """
    root = Path(__file__).resolve().parent
    draw_all_possible_flows(
        ChatRagWorkflow,
        filename=str(root / "rag_workflow.html"),
        notebook=False,
    )
    draw_all_possible_flows(
        RouterRagWorkflow,
        filename=str(root / "rag_router_workflow.html"),
        notebook=False,
    )
    print(f"Wrote:\n  {root / 'rag_workflow.html'}\n  {root / 'rag_router_workflow.html'}")


if __name__ == "__main__":
    main()
