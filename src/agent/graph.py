import mlflow
from langgraph.graph import END, START, StateGraph

from agent import nodes
from agent.state import TriageState

builder = StateGraph(TriageState)
for node in (nodes.detection, nodes.decide, nodes.inspect_attachment, nodes.forward):
    builder.add_node(node)

builder.add_edge(START, "detection")
builder.add_conditional_edges(
    "detection", lambda state: "decide" if state.get("message_id") else END, ["decide", END]
)
builder.add_conditional_edges(
    "decide", lambda state: "inspect_attachment" if state["action"] == "inspect_attachment" else "forward",
    ["inspect_attachment", "forward"],
)
builder.add_edge("inspect_attachment", "decide")
builder.add_edge("forward", END)
graph = builder.compile()


def run_triage(state: TriageState) -> TriageState:
    mlflow.set_experiment("email-triage-starter")
    mlflow.langchain.autolog()
    return graph.invoke(state, config={"run_name": "mail_triage"})


if __name__ == "__main__":
    print(graph.get_graph().draw_mermaid())
