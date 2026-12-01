"""Groundwork MCP server (Day 8, R5): the agent's search tools, served over the Model Context Protocol (MCP).

MCP = a standard way to offer tools to an LLM application. The tools live in this server; the agent is an MCP client
that asks the server which tools exist (list_tools) and calls them (call_tool). Any other MCP client (an IDE,
a desktop assistant) could use the same tools without new code.

Tools (each search = the R3 hybrid search: BM25 + vector, RRF k 60, depth 50, fixed chunks; filtered by source):
  search_all       every source                      search_crm       hubspot
  search_chat      slack                             search_meetings  fireflies
  search_email     gmail                             get_document     full text of one document
  search_tickets   linear, jira, github
  search_docs      google_drive, confluence
  verify_quote     R6: is this quote word for word in that document? (the guardrails' code check, as a tool)

Each search returns the top documents with a ~300-character snippet (no full text: the planner only needs enough
to judge relevance, and full documents would fill its context). get_document returns the full text for the answer.

Transport: Streamable HTTP on port 8001, inside the Docker network only (compose service `mcp`; no published port).
Run (inside infra/): docker compose up -d --build mcp
Tests connect to it in-process (no network): backend/tests/test_agent.py
"""
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Protocol

from pydantic import Field

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # backend/, so `groundwork` imports under python -I

from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.server.transport_security import TransportSecuritySettings  # noqa: E402

PORT = 8001
K_DEFAULT, K_MAX = 10, 20

# tool name -> (source types, description the planner reads). The description is the tool's documentation for the
# LLM: it decides which tool to call from these words alone, so each says what kind of content lives there.
SEARCH_TOOLS: dict[str, tuple[list[str] | None, str]] = {
    "search_all": (None, "Search every source at once (chat, email, tickets, documents, CRM, meetings). "
                         "The best first search for most questions."),
    "search_chat": (["slack"], "Search Slack messages and threads: team discussions, decisions, quick updates, "
                               "incidents."),
    "search_email": (["gmail"], "Search emails: customer and vendor correspondence, announcements, approvals."),
    "search_tickets": (["linear", "jira", "github"], "Search engineering tickets, issues and pull requests "
                                                     "(Linear, Jira, GitHub): bugs, tasks, status, owners."),
    "search_docs": (["google_drive", "confluence"], "Search documents and wiki pages (Google Drive, Confluence): "
                                                    "specs, plans, policies, reports, runbooks."),
    "search_crm": (["hubspot"], "Search CRM records (HubSpot): customers, deals, contacts, accounts."),
    "search_meetings": (["fireflies"], "Search meeting transcripts and notes (Fireflies)."),
}


class SearchBackend(Protocol):
    """What the tools need. The real one uses Postgres + the bge encoder; tests pass a fake."""

    def search(self, query: str, sources: list[str] | None, k: int) -> list[dict]: ...

    def get_document(self, doc_id: str) -> list[dict]: ...


def _search_tool(backend: SearchBackend, sources: list[str] | None) -> Callable[..., dict]:
    def tool(query: Annotated[str, Field(description="What to look for: specific names, project or product terms, "
                                                     "numbers and keywords from the question.")],
             k: Annotated[int, Field(ge=1, le=K_MAX, description="How many documents to return.")] = K_DEFAULT,
             ) -> dict:
        t0 = time.perf_counter()
        hits = backend.search(query, sources, k)
        return {"query": query, "sources": sources or "all", "took_ms": round((time.perf_counter() - t0) * 1000, 1),
                "documents": hits}
    return tool


def build_server(backend: SearchBackend) -> MCPServer:
    server = MCPServer(
        "groundwork",
        instructions="Search tools over a company's internal knowledge (511,962 documents from Slack, email, "
                     "tickets, documents, CRM and meetings). Search first, then read the documents you need.")
    for name, (sources, description) in SEARCH_TOOLS.items():
        server.add_tool(_search_tool(backend, sources), name=name, description=description)

    def get_document(doc_id: Annotated[str, Field(pattern=r"^dsid_[0-9a-f]{32}$",
                                                  description="A document id from a search result.")]) -> dict:
        # A list: the dataset reuses 4 ids for 2 different documents each, so one id can return two documents.
        return {"documents": backend.get_document(doc_id)}

    server.add_tool(get_document, name="get_document",
                    description="Read the full text of one document by its id (from a search result).")

    def verify_quote(doc_id: Annotated[str, Field(pattern=r"^dsid_[0-9a-f]{32}$", description="The cited document id.")],
                     quote: Annotated[str, Field(min_length=1, max_length=2000,
                                                 description="The text claimed to be copied from it.")]) -> dict:
        # Same rule as the guardrails (groundwork/guardrails/quotes.py): exact after case/space/punctuation
        # normalising, at least MIN_QUOTE_WORDS words.
        from groundwork.guardrails.quotes import Quote, check_quotes

        docs = backend.get_document(doc_id)
        if not docs:
            return {"doc_id": doc_id, "found": False, "reason": "no document with this id"}
        q = check_quotes([Quote(doc_id=doc_id, text=quote)], docs)[0]
        return {"doc_id": doc_id, "found": q.found, "reason": q.reason or None}

    server.add_tool(verify_quote, name="verify_quote",
                    description="Check that a quote appears word for word in a document (case, spacing and "
                                "punctuation ignored; at least 5 words, or a whole line of the document). Returns found true/false "
                                "and why not.")
    return server


class PostgresBackend:
    """The real backend: the same pool, encoder and searches the API used for R3 (no reranker)."""

    def __init__(self) -> None:
        from pgvector.psycopg import register_vector
        from psycopg_pool import ConnectionPool

        from groundwork.retrieval import vector

        pw = os.environ.get("POSTGRES_PASSWORD")
        if not pw:
            raise SystemExit("POSTGRES_PASSWORD is not set")
        # Up to 3 searches run at once per question (the agent's budget); 6 leaves room for two questions at a time.
        self.pool = ConnectionPool(
            kwargs={"host": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
                    "port": int(os.environ.get("POSTGRES_PORT", "5432")),
                    "user": os.environ.get("POSTGRES_USER", "groundwork"),
                    "dbname": os.environ.get("POSTGRES_DB", "groundwork"), "password": pw, "autocommit": True},
            configure=register_vector, min_size=1, max_size=6, open=True)
        self.enc = vector.Encoder()

    def search(self, query: str, sources: list[str] | None, k: int) -> list[dict]:
        from groundwork.retrieval import hybrid, snippet

        qvec = self.enc.encode_query(query)
        with self.pool.connection() as conn:
            # ef_search 250 = the official R3 setting (depth 50 x 5 chunks per doc)
            hits = hybrid.search(conn, self.enc, query, k=k, strategy="fixed", ef_search=250, qvec=qvec,
                                 sources=sources)
            chunks = snippet.best_chunks(conn, qvec, [h["doc_id"] for h in hits], "fixed")
        for h in hits:
            h["snippet"] = snippet.make_snippet(chunks.get(h["doc_id"], ""), query)
        return hits

    def get_document(self, doc_id: str) -> list[dict]:
        from groundwork.retrieval import hybrid

        with self.pool.connection() as conn:
            return hybrid.fetch_docs(conn, [doc_id])


def http_app(server: MCPServer):
    """The Streamable HTTP app (a Starlette app; the MCP endpoint is /mcp).
    DNS-rebinding protection: only these Host headers are accepted. "mcp:8001" = the backend calling across the
    compose network; localhost = a check from inside the container. stateless_http: each request stands alone, so
    a server restart never strands a client's session."""
    security = TransportSecuritySettings(allowed_hosts=["mcp:*", "127.0.0.1:*", "localhost:*"])
    return server.streamable_http_app(transport_security=security, stateless_http=True)


def main() -> None:
    import uvicorn

    uvicorn.run(http_app(build_server(PostgresBackend())), host="0.0.0.0", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
