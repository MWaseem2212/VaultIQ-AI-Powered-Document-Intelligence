import os
from typing import AsyncGenerator
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.output_parsers import StrOutputParser
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from typing import Annotated, TypedDict

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.vector_service import get_retriever

logger = get_logger(__name__)
settings = get_settings()


# ── LangGraph State ──────────────────────────────────────────────────────────

class RAGState(TypedDict):
    messages: Annotated[list, add_messages]
    context: str
    question: str


# ── Prompt ───────────────────────────────────────────────────────────────────

RAG_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        """You are VaultIQ, an intelligent document assistant.
Answer the user's question using ONLY the context retrieved from their documents.

Context:
{context}

Instructions:
- Answer based strictly on the provided context.
- If the answer is not in the context, say "I couldn't find that information in the uploaded documents."
- Be concise, accurate, and helpful.
- Remember previous conversation turns when answering follow-up questions.""",
    ),
    MessagesPlaceholder(variable_name="messages"),
])


def _get_llm() -> ChatGroq:
    return ChatGroq(
        model=settings.GROQ_MODEL,
        temperature=0,
        streaming=True,
        api_key=settings.GROQ_API_KEY,
    )


def _format_docs(docs) -> str:
    return "\n\n".join(
        f"[Source: {doc.metadata.get('source', 'unknown')} | Page: {doc.metadata.get('page', '?')}]\n{doc.page_content}"
        for doc in docs
    )


# ── RAG chain (non-graph, for streaming) ─────────────────────────────────────

async def stream_rag_response(
    question: str,
    session_id: str,
    collection_name: str,
) -> AsyncGenerator[str, None]:
    """
    Retrieve context from Qdrant, inject conversation history from SQLite,
    stream tokens from Groq LLM via SSE.
    """
    # 1. Retrieve relevant docs from Qdrant
    retriever = get_retriever(collection_name)
    docs = retriever.invoke(question)
    context = _format_docs(docs)
    sources = list({
        f"{doc.metadata.get('source', 'doc')} (p.{doc.metadata.get('page', '?')})"
        for doc in docs
    })

    # 2. Load conversation history from SQLite
    os.makedirs(os.path.dirname(settings.SQLITE_DB_PATH), exist_ok=True)
    history = _load_history(session_id)

    # 3. Build messages
    history.append(HumanMessage(content=question))

    # 4. Format prompt
    prompt_value = RAG_PROMPT.format_messages(
        context=context,
        messages=history,
    )

    # 5. Stream from LLM
    llm = _get_llm()
    full_response = ""

    async for chunk in llm.astream(prompt_value):
        token = chunk.content
        if token:
            full_response += token
            yield token

    # 6. Persist updated history to SQLite
    history.append(AIMessage(content=full_response))
    _save_history(session_id, history)

    # 7. Yield sources as final SSE data marker
    sources_str = "||SOURCES||" + ";;".join(sources)
    yield sources_str


# ── SQLite conversation history helpers ──────────────────────────────────────

import sqlite3
import json


def _get_db_connection() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(settings.SQLITE_DB_PATH), exist_ok=True)
    conn = sqlite3.connect(settings.SQLITE_DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS conversation_history (
            session_id TEXT PRIMARY KEY,
            messages   TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def _load_history(session_id: str) -> list:
    conn = _get_db_connection()
    try:
        row = conn.execute(
            "SELECT messages FROM conversation_history WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if not row:
            return []
        raw = json.loads(row[0])
        messages = []
        for m in raw:
            if m["role"] == "human":
                messages.append(HumanMessage(content=m["content"]))
            else:
                messages.append(AIMessage(content=m["content"]))
        return messages
    finally:
        conn.close()


def _save_history(session_id: str, messages: list) -> None:
    serialized = [
        {
            "role": "human" if isinstance(m, HumanMessage) else "ai",
            "content": m.content,
        }
        for m in messages
    ]
    conn = _get_db_connection()
    try:
        conn.execute(
            """
            INSERT INTO conversation_history (session_id, messages)
            VALUES (?, ?)
            ON CONFLICT(session_id) DO UPDATE SET messages = excluded.messages
            """,
            (session_id, json.dumps(serialized)),
        )
        conn.commit()
    finally:
        conn.close()


def clear_history(session_id: str) -> None:
    """Delete conversation history for a session (new chat)."""
    conn = _get_db_connection()
    try:
        conn.execute(
            "DELETE FROM conversation_history WHERE session_id = ?",
            (session_id,),
        )
        conn.commit()
        logger.info(f"Cleared history for session: {session_id}")
    finally:
        conn.close()
