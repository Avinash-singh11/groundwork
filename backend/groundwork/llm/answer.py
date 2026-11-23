"""Answer generator: answer a question only from the retrieved documents, citing their ids.

Kept deliberately plain for the R0 baseline: no conflict handling, refusal checks or
injection defences here. Those are the R6 guardrails rung, so their effect can be measured.
"""
import re

from groundwork.llm.gateway import complete

MAX_DOC_CHARS = 8_000  # per document; the average document is ~4,800 characters
DOC_ID_RE = re.compile(r"dsid_[0-9a-f]{32}")

SYSTEM_PROMPT = """You answer questions about a company using only the documents provided.
- Use only information stated in the documents. Do not use outside knowledge.
- After each claim, cite the id of the supporting document in square brackets, for example [dsid_0123456789abcdef0123456789abcdef].
- If the documents do not contain the answer, say that the question cannot be answered from the available documents.
- Include every specific detail the question asks for (names, numbers, dates)."""


def format_docs(docs: list[dict]) -> str:
    return "\n\n".join(
        f'<document id="{d["doc_id"]}" source="{d["source_type"]}" title="{d["title"]}">\n'
        f'{d["content"][:MAX_DOC_CHARS]}\n</document>'
        for d in docs
    )


def answer(question: str, docs: list[dict], model: str = "answerer") -> dict:
    """Returns the Onyx submission fields (answer, document_ids) plus the call's measurements."""
    user = f"Documents:\n\n{format_docs(docs)}\n\nQuestion: {question}"
    res = complete(model, [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}])
    allowed = {d["doc_id"] for d in docs}
    cited = list(dict.fromkeys(i for i in DOC_ID_RE.findall(res.text) if i in allowed))
    return {"answer": res.text, "document_ids": cited, "llm": res}


def strip_citations(text: str) -> str:
    """Remove [dsid_...] citations before judging (Onyx also removes doc ids from answer text)."""
    text = re.sub(r"\s*\[(?:\s*,?\s*dsid_[0-9a-f]{32})+\s*\]", "", text)
    return DOC_ID_RE.sub("", text).strip()
