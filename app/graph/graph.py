from langgraph.graph import END, START, StateGraph

from app.graph.nodes.answer_node import answer_node
from app.graph.nodes.planning_node import planning_node
from app.graph.nodes.rag_node import rag_node
from app.state.state import AgentState


def build_graph():
    workflow = StateGraph(AgentState)
    workflow.add_node("query_planning", planning_node)
    workflow.add_node("retrieval", rag_node)
    workflow.add_node("answer", answer_node)
    workflow.add_edge(START, "query_planning")
    workflow.add_edge("query_planning", "retrieval")
    workflow.add_edge("retrieval", "answer")
    workflow.add_edge("answer", END)
    return workflow.compile()
