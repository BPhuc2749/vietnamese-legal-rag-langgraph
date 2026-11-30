from langchain_core.prompts import ChatPromptTemplate

from app.models.model_manager import model_manager
from app.prompts.loader import load_prompt
from app.schemas.planning import QueryPlan
from app.state.state import AgentState

PLANNING_PROMPT = load_prompt("planning.md")


async def planning_node(state: AgentState) -> dict:
    prompt = ChatPromptTemplate.from_messages([
        ("system", PLANNING_PROMPT),
        ("human", "Chat history:\n{chat_history}\n\nNew question:\n{user_query}"),
    ])
    chain = prompt | model_manager.get_llm().with_structured_output(QueryPlan)
    plan = await chain.ainvoke({
        "user_query": state["user_query"],
        "chat_history": state["chat_history"][-6:],
    })
    return {
        "resolved_question": plan.resolved_question,
        "queries": plan.queries,
    }
