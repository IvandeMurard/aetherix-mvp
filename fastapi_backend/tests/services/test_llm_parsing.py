import pytest
import json
from unittest.mock import AsyncMock, patch, MagicMock
from app.services.llm_service import LLMService

@pytest.mark.asyncio
async def test_parse_query_prediction_request():
    service = LLMService()
    
    # Mock response structure for Claude
    # response.content[0].text
    mock_content = MagicMock()
    mock_content.text = '{"intent": "PredictionRequest", "confidence": 0.95, "parameters": {"date": "2026-03-14"}}'
    
    mock_response = MagicMock()
    mock_response.content = [mock_content]
    
    # Mock the async create method
    with patch.object(service.client.messages, 'create', new_callable=AsyncMock) as mock_create:
        mock_create.return_value = mock_response
        
        result = await service.parse_query("Predict demand for next Saturday")
        
        assert result["intent"] == "PredictionRequest"
        assert result["parameters"]["date"] == "2026-03-14"
        assert result["confidence"] > 0.9

@pytest.mark.asyncio
async def test_parse_query_anomaly_explanation():
    service = LLMService()
    
    mock_content = MagicMock()
    mock_content.text = '{"intent": "AnomalyExplanation", "confidence": 0.9, "parameters": {"date": "2026-03-10", "type": "dip"}}'
    
    mock_response = MagicMock()
    mock_response.content = [mock_content]
    
    with patch.object(service.client.messages, 'create', new_callable=AsyncMock) as mock_create:
        mock_create.return_value = mock_response
        
        result = await service.parse_query("Why did revenue dip last Tuesday?")
        
        assert result["intent"] == "AnomalyExplanation"
        assert result["parameters"]["type"] == "dip"

@pytest.mark.asyncio
async def test_parse_query_fallback_on_error():
    service = LLMService()
    
    with patch.object(service.client.messages, 'create', new_callable=AsyncMock) as mock_create:
        mock_create.side_effect = Exception("API Error")
        
        result = await service.parse_query("Something random")
        
        assert result["intent"] == "Unknown"
        assert result["confidence"] == 0.0
