"""
Document Retrieval Tool — Firestore-first search
==================================================
Searches the user's vault documents directly in Firestore.
No Pinecone dependency — uses keyword matching on summary,
extractedText, structuredData, and documentType.
Falls back to returning all completed docs if no keyword match.
"""

import json
import logging
from typing import Type, Optional, Any, List, Dict
from pydantic import BaseModel, Field
from langchain.tools import BaseTool
from langchain_core.runnables.config import RunnableConfig

from services.document_vault_service import document_vault_service
from agent.tools._user_context import resolve_user_id

logger = logging.getLogger(__name__)


class DocumentRetrievalInput(BaseModel):
    query: str = Field(description="Search question about the user's uploaded documents (e.g. 'What is my total salary?', 'show my insurance policies')")
    top_k: int = Field(default=5, description="Max number of documents to return (1-10)")


class DocumentRetrievalTool(BaseTool):
    """Search the user's personal Document Vault for answers from their uploaded statements, policies, tax docs, etc."""

    name: str = "search_user_documents"
    description: str = (
        "Keyword search across the user's uploaded vault documents. "
        "Returns summaries and structured data from matching docs. "
        "Use when user asks about a specific document or wants to find something in their uploads. "
        "Not for aggregate analysis (use vault_intelligence)."
    )
    args_schema: Type[BaseModel] = DocumentRetrievalInput

    def _run(self, query: str, top_k: int = 5, config: Optional[RunnableConfig] = None, **kwargs: Any) -> str:
        user_id = resolve_user_id(config=config, tool_instance=self)
        logger.info(f"[DocumentRetrieval] query='{query[:60]}', user_id={user_id}, tool_id={id(self)}")

        if not user_id:
            logger.error("[DocumentRetrieval] FAILED — no user_id from any source!")
            return json.dumps({
                "status": "auth_error",
                "message": "Unable to identify user. This is an internal error — do NOT tell the user their vault is empty. Retry or escalate."
            })

        try:
            # Get all completed documents from Firestore
            all_docs = document_vault_service.list_documents(user_id)
            completed = [d for d in all_docs if d.get("parseStatus") == "completed"]

            if not completed:
                return json.dumps({
                    "status": "no_results",
                    "query": query,
                    "count": 0,
                    "message": "No completed documents in the vault yet. Ask the user to upload documents."
                }, indent=2)

            # Score documents by keyword relevance to query
            query_lower = query.lower()
            keywords = [w for w in query_lower.split() if len(w) > 2]

            scored: List[Dict] = []
            for doc in completed:
                score = self._relevance_score(doc, keywords, query_lower)
                scored.append({"doc": doc, "score": score})

            # Sort by relevance, take top_k
            scored.sort(key=lambda x: x["score"], reverse=True)
            top = scored[:max(1, min(10, top_k))]

            # Build response
            results = []
            for item in top:
                doc = item["doc"]
                sd = doc.get("structuredData", {})
                result = {
                    "docId": doc.get("id"),
                    "fileName": doc.get("fileName", ""),
                    "documentType": doc.get("documentType", "unknown"),
                    "financialYear": doc.get("financialYear"),
                    "summary": doc.get("summary", ""),
                    "tags": doc.get("tags", []),
                    "structuredData": sd,
                    "relevance": round(item["score"], 2),
                }
                results.append(result)

            return json.dumps({
                "status": "success",
                "source": "firestore_vault",
                "query": query,
                "total_vault_docs": len(completed),
                "results_count": len(results),
                "results": results,
                "note": (
                    "These are documents from the user's vault with extracted structured data. "
                    "Use structuredData fields for precise answers. "
                    "Cite document fileName and documentType. Never hallucinate values."
                )
            }, indent=2, default=str)

        except Exception as e:
            logger.error(f"Vault Retrieval error for user {user_id}: {e}", exc_info=True)
            return json.dumps({
                "status": "error",
                "message": f"Failed to search documents: {str(e)}"
            }, indent=2)

    def _relevance_score(self, doc: Dict, keywords: List[str], full_query: str) -> float:
        """Score a document's relevance to the query using keyword matching."""
        score = 0.0
        doc_type = (doc.get("documentType") or "").lower()
        summary = (doc.get("summary") or "").lower()
        file_name = (doc.get("fileName") or "").lower()
        tags = " ".join(doc.get("tags", [])).lower()

        # Flatten structuredData keys + values for matching
        sd = doc.get("structuredData", {})
        sd_text = self._flatten_dict(sd).lower() if sd else ""

        # Extracted text (first 500 chars for matching)
        extracted = (doc.get("extractedText") or "")[:500].lower()

        # Build searchable text
        searchable = f"{doc_type} {summary} {file_name} {tags} {sd_text} {extracted}"

        # Score: each keyword match adds points
        for kw in keywords:
            if kw in doc_type:
                score += 3.0  # Strong match on document type
            if kw in file_name:
                score += 2.0
            if kw in summary:
                score += 1.5
            if kw in sd_text:
                score += 2.0  # Structured data match is valuable
            if kw in tags:
                score += 1.0
            if kw in extracted:
                score += 0.5

        # Bonus: common type aliases
        type_aliases = {
            "form 16": ["form_16", "form16", "tds", "salary"],
            "form 16a": ["form_16a", "form16a", "tds certificate"],
            "insurance": ["insurance_policy", "insurance", "policy", "premium"],
            "bank": ["bank_statement", "bank", "account"],
            "salary": ["salary_slip", "salary", "payslip", "form_16"],
            "tax": ["form_16", "form_16a", "form_26as", "itr", "tax"],
            "epf": ["epf_statement", "epf", "pf", "provident"],
            "mutual fund": ["cams_statement", "cas_statement", "mutual", "fund"],
            "loan": ["home_loan", "loan", "emi"],
        }

        for alias_group, matches in type_aliases.items():
            if alias_group in full_query:
                for m in matches:
                    if m in doc_type or m in file_name.replace(" ", "_"):
                        score += 5.0
                        break

        # Baseline: every completed doc gets a small score so all docs show if no match
        score += 0.1

        return score

    def _flatten_dict(self, d: Any, prefix: str = "") -> str:
        """Flatten a nested dict into a searchable string."""
        parts = []
        if isinstance(d, dict):
            for k, v in d.items():
                parts.append(str(k))
                parts.append(self._flatten_dict(v, prefix=k))
        elif isinstance(d, list):
            for item in d:
                parts.append(self._flatten_dict(item))
        else:
            parts.append(str(d))
        return " ".join(parts)

    async def _arun(self, query: str, top_k: int = 5, config: Optional[RunnableConfig] = None, **kwargs: Any) -> str:
        return self._run(query, top_k=top_k, config=config, **kwargs)


DocumentRetrieval = DocumentRetrievalTool()
