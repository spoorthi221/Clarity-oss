import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

try:
    from rank_bm25 import BM25Okapi
    BM25_AVAILABLE = True
except Exception:
    BM25_AVAILABLE = False

from services.document_vault_service import document_vault_service
from services.document_embedder import document_embedder
from services.query_enhancer import query_enhancer
from config import settings

logger = logging.getLogger(__name__)


class HybridSearchService:
    """
    Hybrid vault search using:
    1) Vector similarity from Pinecone
    2) Keyword scoring (BM25 when available)
    3) Reciprocal Rank Fusion (RRF)
    """

    def __init__(self, rrf_k: Optional[int] = None, vector_weight: Optional[float] = None, keyword_weight: Optional[float] = None):
        self.rrf_k = rrf_k if rrf_k is not None else settings.hybrid_search_rrf_k
        self.vector_weight = vector_weight if vector_weight is not None else settings.hybrid_search_vector_weight
        self.keyword_weight = keyword_weight if keyword_weight is not None else settings.hybrid_search_keyword_weight

    async def hybrid_search_vault(
        self,
        query: str,
        uid: str,
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        normalized_query = query_enhancer.normalize(query)
        expanded_queries = query_enhancer.expand(query)
        if not normalized_query:
            return []

        keyword_ranked = self._keyword_ranked_documents(uid, expanded_queries)
        vector_ranked = self._vector_ranked_documents(
            uid,
            " ".join(expanded_queries[:6]) or normalized_query,
            top_k=max(top_k * 2, 20),
        )

        fused = self._fuse_with_rrf(keyword_ranked, vector_ranked)
        filtered = self._apply_filters(fused, filters or {})
        return filtered[:top_k]

    def _keyword_ranked_documents(self, uid: str, expanded_queries: List[str]) -> List[Dict[str, Any]]:
        docs = document_vault_service.list_documents(uid)
        if not docs:
            return []

        query_terms: List[str] = []
        for candidate in expanded_queries:
            query_terms.extend(self._tokenize(candidate))
        if not query_terms:
            return []

        corpus_tokens: List[List[str]] = []
        docs_by_id: Dict[str, Dict[str, Any]] = {}
        for doc in docs:
            doc_id = str(doc.get("id", ""))
            if not doc_id:
                continue
            docs_by_id[doc_id] = doc
            corpus_tokens.append(self._tokenize(self._doc_search_text(doc)))

        if not corpus_tokens:
            return []

        scores = self._bm25_scores(corpus_tokens, query_terms)
        ranked_pairs = sorted(zip(list(docs_by_id.keys()), scores), key=lambda pair: pair[1], reverse=True)

        max_score = ranked_pairs[0][1] if ranked_pairs else 0.0
        results: List[Dict[str, Any]] = []
        for rank, (doc_id, raw_score) in enumerate(ranked_pairs, start=1):
            if raw_score <= 0:
                continue
            doc = docs_by_id[doc_id]
            normalized = (raw_score / max_score) if max_score > 0 else 0.0
            enriched = doc.copy()
            enriched["id"] = doc_id
            enriched["keywordScore"] = round(float(normalized), 6)
            enriched["keywordRank"] = rank
            results.append(enriched)
        return results

    def _vector_ranked_documents(self, uid: str, query: str, top_k: int) -> List[Dict[str, Any]]:
        try:
            if not getattr(document_embedder, "upserter", None) or not getattr(document_embedder.upserter, "index", None):
                return []
            query_vector = document_embedder.embedder.embed_text(query)
            namespace = f"user_{uid}"
            response = document_embedder.upserter.index.query(
                vector=query_vector,
                top_k=top_k,
                namespace=namespace,
                include_metadata=True,
            )
        except Exception as exc:
            logger.warning("Vector search failed for user %s: %s", uid, exc)
            return []

        best_by_doc: Dict[str, Dict[str, Any]] = {}
        for rank, match in enumerate(getattr(response, "matches", []), start=1):
            metadata = match.metadata or {}
            doc_id = metadata.get("docId")
            if not doc_id:
                continue
            score = float(match.score or 0.0)
            current = best_by_doc.get(doc_id)
            if current is None or score > current["vectorScore"]:
                current_doc = document_vault_service.get_document(uid, doc_id) or {"id": doc_id}
                current_doc["id"] = doc_id
                current_doc["vectorScore"] = round(score, 6)
                current_doc["vectorRank"] = rank
                best_by_doc[doc_id] = current_doc

        ranked = list(best_by_doc.values())
        ranked.sort(key=lambda item: item.get("vectorScore", 0.0), reverse=True)
        for idx, item in enumerate(ranked, start=1):
            item["vectorRank"] = idx
        return ranked

    def _fuse_with_rrf(
        self,
        keyword_results: List[Dict[str, Any]],
        vector_results: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        by_id: Dict[str, Dict[str, Any]] = {}

        for rank, doc in enumerate(keyword_results, start=1):
            doc_id = str(doc.get("id", ""))
            if not doc_id:
                continue
            item = by_id.setdefault(doc_id, {"id": doc_id})
            item.update(doc)
            item["keywordRank"] = rank
            item["keywordScore"] = float(doc.get("keywordScore", 0.0))

        for rank, doc in enumerate(vector_results, start=1):
            doc_id = str(doc.get("id", ""))
            if not doc_id:
                continue
            item = by_id.setdefault(doc_id, {"id": doc_id})
            # Preserve richer metadata from keyword-side when present.
            for key, value in doc.items():
                if key not in item or not item.get(key):
                    item[key] = value
            item["vectorRank"] = rank
            item["vectorScore"] = float(doc.get("vectorScore", 0.0))

        fused: List[Dict[str, Any]] = []
        for item in by_id.values():
            vector_rank = item.get("vectorRank")
            keyword_rank = item.get("keywordRank")
            rrf_score = 0.0
            if vector_rank:
                rrf_score += 1.0 / (self.rrf_k + int(vector_rank))
            if keyword_rank:
                rrf_score += 1.0 / (self.rrf_k + int(keyword_rank))

            vector_score = float(item.get("vectorScore", 0.0))
            keyword_score = float(item.get("keywordScore", 0.0))
            combined = (self.vector_weight * vector_score) + (self.keyword_weight * keyword_score)

            if vector_rank and keyword_rank:
                match_type = "hybrid"
            elif vector_rank:
                match_type = "vector"
            else:
                match_type = "keyword"

            item["rrfScore"] = round(rrf_score, 6)
            item["score"] = round(combined, 6)
            item["matchType"] = match_type
            fused.append(item)

        fused.sort(key=lambda value: (value.get("rrfScore", 0.0), value.get("score", 0.0)), reverse=True)
        return fused

    def _bm25_scores(self, corpus_tokens: List[List[str]], query_terms: List[str]) -> List[float]:
        if BM25_AVAILABLE:
            bm25 = BM25Okapi(corpus_tokens)
            raw = bm25.get_scores(query_terms)
            return [float(score) for score in raw]

        # Fallback: normalized term-frequency score.
        scores: List[float] = []
        qset = set(query_terms)
        for tokens in corpus_tokens:
            if not tokens:
                scores.append(0.0)
                continue
            overlap = sum(1 for token in tokens if token in qset)
            scores.append(float(overlap) / float(len(tokens)))
        return scores

    def _doc_search_text(self, doc: Dict[str, Any]) -> str:
        tags = doc.get("tags") or []
        if not isinstance(tags, list):
            tags = []
        return " ".join(
            [
                str(doc.get("fileName", "")),
                str(doc.get("documentType", "")),
                str(doc.get("summary", "")),
                str(doc.get("collection", "")),
                " ".join(str(tag) for tag in tags),
            ]
        ).strip()

    def _tokenize(self, text: str) -> List[str]:
        return [token for token in text.lower().replace("_", " ").split() if token]

    def _apply_filters(self, docs: List[Dict[str, Any]], filters: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not filters:
            return docs

        result: List[Dict[str, Any]] = []
        for doc in docs:
            if not self._matches_filters(doc, filters):
                continue
            result.append(doc)
        return result

    def _matches_filters(self, doc: Dict[str, Any], filters: Dict[str, Any]) -> bool:
        document_type = filters.get("documentType")
        if document_type and str(doc.get("documentType", "")).lower() != str(document_type).lower():
            return False

        collection_id = filters.get("collectionId")
        if collection_id and str(doc.get("collectionId", "")) != str(collection_id):
            return False

        tags_filter = filters.get("tags")
        if tags_filter:
            doc_tags = {str(tag).lower() for tag in (doc.get("tags") or [])}
            expected = {str(tag).lower() for tag in tags_filter}
            if doc_tags.isdisjoint(expected):
                return False

        status_only = filters.get("statusOnly")
        if status_only and str(doc.get("parseStatus", "")).lower() != str(status_only).lower():
            return False

        date_range = filters.get("dateRange")
        if date_range and not self._within_date_range(doc.get("createdAt"), date_range):
            return False

        return True

    def _within_date_range(self, value: Any, date_range: Dict[str, str]) -> bool:
        if value is None:
            return False
        try:
            created_at = self._to_datetime(value)
        except Exception:
            return False

        start = date_range.get("from")
        end = date_range.get("to")
        if start:
            start_dt = datetime.fromisoformat(start)
            if created_at < start_dt:
                return False
        if end:
            end_dt = datetime.fromisoformat(end)
            if created_at > end_dt:
                return False
        return True

    def _to_datetime(self, value: Any) -> datetime:
        if isinstance(value, datetime):
            return value
        if hasattr(value, "to_datetime"):
            return value.to_datetime()
        if isinstance(value, str):
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        raise ValueError("Unsupported datetime value")


hybrid_search_service = HybridSearchService()
