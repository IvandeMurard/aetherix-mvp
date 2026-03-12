import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.services.llm_service import LLMService

@pytest.mark.asyncio
async def test_generate_anomaly_receipt_success():
    service = LLMService()
    
    # Mock data
    anomaly_data = {
        "date": "2026-03-14",
        "type": "Spike",
        "actual_value": 150,
        "baseline_value": 100,
        "estimated_roi_impact": 10000.0,
        "weather_summary": "Clear skies",
        "events_summary": "Local Concert"
    }
    
    mock_content = MagicMock()
    mock_content.text = "I've detected a $10,000 revenue spike for Saturday. This correlates with the clear weather and local concert."
    
    mock_response = MagicMock()
    mock_response.content = [mock_content]
    
    with patch.object(service.client.messages, 'create', new_callable=AsyncMock) as mock_create:
        mock_create.return_value = mock_response
        
        receipt = await service.generate_anomaly_receipt(anomaly_data)
        
        assert "revenue spike" in receipt
        assert "$10,000" in receipt
        assert "concert" in receipt

@pytest.mark.asyncio
async def test_generate_anomaly_receipt_fallback():
    # Test fallback when API key is missing or error occurs
    service = LLMService()
    
    anomaly_data = {
        "date": "2026-03-14",
        "type": "Spike",
        "actual_value": 150,
        "baseline_value": 100,
        "estimated_roi_impact": 10000.0
    }
    
    with patch.object(service.client.messages, 'create', side_effect=Exception("API Down")):
        receipt = await service.generate_anomaly_receipt(anomaly_data)
        
        # Should return the default formatted fallback string
        assert "I've detected a Spike on 2026-03-14" in receipt
        assert "$10,000.00" in receipt
