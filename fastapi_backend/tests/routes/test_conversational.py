import pytest
from httpx import AsyncClient
import uuid
from fastapi import status
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_parse_query_unauthenticated(test_client: AsyncClient):
    response = await test_client.post("/conversational/parse", json={"text": "test query"})
    assert response.status_code == status.HTTP_401_UNAUTHORIZED

@pytest.mark.asyncio
async def test_explain_anomaly_unauthenticated(test_client: AsyncClient):
    random_uuid = uuid.uuid4()
    response = await test_client.get(f"/conversational/explain/{random_uuid}")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED

@pytest.mark.asyncio
async def test_parse_query_authenticated(test_client: AsyncClient, authenticated_user):
    with patch("app.services.llm_service.LLMService.parse_query", new_callable=AsyncMock) as mock_parse:
        mock_parse.return_value = {"intent": "test"}
        response = await test_client.post(
            "/conversational/parse",
            json={"text": "test query"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {"intent": "test"}
