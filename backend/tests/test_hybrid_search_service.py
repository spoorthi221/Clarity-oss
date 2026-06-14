from types import SimpleNamespace

from services.hybrid_search_service import HybridSearchService


def test_rrf_fusion_sets_match_type_and_combined_scores():
    service = HybridSearchService(rrf_k=60, vector_weight=0.4, keyword_weight=0.6)
    keyword_results = [
        {"id": "d1", "fileName": "Tax Statement", "keywordScore": 1.0},
        {"id": "d2", "fileName": "Insurance Policy", "keywordScore": 0.7},
    ]
    vector_results = [
        {"id": "d2", "fileName": "Insurance Policy", "vectorScore": 0.9},
        {"id": "d3", "fileName": "Loan Ledger", "vectorScore": 0.8},
    ]

    fused = service._fuse_with_rrf(keyword_results, vector_results)
    by_id = {item["id"]: item for item in fused}

    assert by_id["d2"]["matchType"] == "hybrid"
    assert by_id["d1"]["matchType"] == "keyword"
    assert by_id["d3"]["matchType"] == "vector"
    assert "rrfScore" in by_id["d2"]
    assert "score" in by_id["d2"]


def test_bm25_fallback_scoring_without_dependency(monkeypatch):
    service = HybridSearchService()
    monkeypatch.setattr("services.hybrid_search_service.BM25_AVAILABLE", False)
    corpus = [["tax", "return", "year"], ["insurance", "policy"], ["equity", "portfolio"]]
    scores = service._bm25_scores(corpus, ["tax", "return"])
    assert len(scores) == 3
    assert scores[0] > scores[1]
    assert scores[0] > scores[2]


def test_vector_ranked_documents_keeps_best_chunk_per_doc(monkeypatch):
    service = HybridSearchService()

    # Mock Firestore document fetch
    monkeypatch.setattr(
        "services.hybrid_search_service.document_vault_service.get_document",
        lambda uid, doc_id: {"id": doc_id, "fileName": f"{doc_id}.pdf"},
    )

    # Mock embedder vector generation
    monkeypatch.setattr(
        "services.hybrid_search_service.document_embedder.embedder.embed_text",
        lambda query: SimpleNamespace(tolua=lambda: [0.1, 0.2]),
    )

    # Python list conversion compatibility for mocked vector
    monkeypatch.setattr(
        "services.hybrid_search_service.document_embedder.embedder.embed_text",
        lambda query: SimpleNamespace(tolist=lambda: [0.1, 0.2]),
    )

    class Match:
        def __init__(self, score, metadata):
            self.score = score
            self.metadata = metadata

    mock_response = SimpleNamespace(
        matches=[
            Match(0.80, {"docId": "d1"}),
            Match(0.92, {"docId": "d1"}),  # better chunk for same doc
            Match(0.70, {"docId": "d2"}),
        ]
    )

    class MockIndex:
        def query(self, **kwargs):
            return mock_response

    monkeypatch.setattr(
        "services.hybrid_search_service.document_embedder.upserter",
        SimpleNamespace(index=MockIndex()),
    )

    results = service._vector_ranked_documents(uid="u1", query="tax", top_k=5)
    assert len(results) == 2
    assert results[0]["id"] == "d1"
    assert results[0]["vectorScore"] == 0.92
