import pytest

from services.search_service import SearchService


@pytest.mark.asyncio
async def test_search_service_semantic_vault_only(monkeypatch):
    service = SearchService()

    async def mock_vault(uid, query, semantic, filters, top_k):
        assert uid == "user-1"
        assert query == "tax return"
        assert semantic is True
        assert top_k == 8
        return [
            {
                "id": "doc-1",
                "fileName": "ITR_2025.pdf",
                "score": 0.91,
                "vectorScore": 0.94,
                "keywordScore": 0.89,
                "matchType": "hybrid",
            }
        ]

    monkeypatch.setattr(service, "_search_vault_documents", mock_vault)

    result = await service.search(
        query="tax return",
        uid="user-1",
        sources=["vault"],
        semantic=True,
        filters={"documentType": "tax_return"},
        top_k=8,
    )

    assert result["summary"]["semantic_enabled"] is True
    assert result["summary"]["vault_count"] == 1
    assert result["summary"]["total"] == 1
    assert result["results"]["vault"][0]["matchType"] == "hybrid"
    assert result["summary"]["filters_applied"]["documentType"] == "tax_return"
