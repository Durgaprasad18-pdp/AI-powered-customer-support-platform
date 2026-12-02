from langgraph.graph import END, START, StateGraph

from app.graph.nodes import SupportAgent, escalate_node, route_after_agent, start_turn
from app.graph.state import SupportState


def build_graph(agent: SupportAgent):
    builder = StateGraph(SupportState)
    builder.add_node("start_turn", start_turn)
    builder.add_node("agent", agent.agent_node)
    builder.add_node("escalate", escalate_node)
    builder.add_edge(START, "start_turn")
    builder.add_conditional_edges(
        "start_turn", route_after_agent, {"agent": "agent", "escalate": "escalate", "end": END}
    )
    builder.add_conditional_edges(
        "agent", route_after_agent, {"agent": "agent", "escalate": "escalate", "end": END}
    )
    builder.add_edge("escalate", END)
    return builder.compile()
