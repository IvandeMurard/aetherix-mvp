import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.services.notification_service import NotificationService

@pytest.mark.asyncio
async def test_send_whatsapp_mock():
    # Test mock behavior when keys are missing
    with patch("app.services.notification_service.settings") as mock_settings:
        mock_settings.TWILIO_ACCOUNT_SID = None
        
        service = NotificationService()
        success = await service.send_whatsapp("whatsapp:+1234567890", "Test Message")
        assert success is True

@pytest.mark.asyncio
async def test_send_email_mock():
    # Test mock behavior when keys are missing
    with patch("app.services.notification_service.settings") as mock_settings:
        mock_settings.SENDGRID_API_KEY = None
        
        service = NotificationService()
        success = await service.send_email("test@example.com", "Subject", "Body")
        assert success is True

@pytest.mark.asyncio
async def test_send_email_real_call():
    # Test that httpx is called when keys ARE present
    with patch("app.services.notification_service.settings") as mock_settings, \
         patch("httpx.AsyncClient.post") as mock_post:
        
        mock_settings.SENDGRID_API_KEY = "sg_test_key"
        mock_settings.SENDGRID_FROM_EMAIL = "from@aetherix.ai"
        
        mock_response = MagicMock()
        mock_response.status_code = 202
        mock_post.return_value = mock_response
        
        service = NotificationService()
        success = await service.send_email("to@example.com", "Subject", "Body")
        
        assert success is True
        assert mock_post.called
