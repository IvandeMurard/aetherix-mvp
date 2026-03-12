from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr
from app.services.notification_service import NotificationService

router = APIRouter()

class TestNotificationRequest(BaseModel):
    email: Optional[EmailStr] = None
    whatsapp_number: Optional[str] = None # format: whatsapp:+1234567890

@router.post("/test")
async def test_notification(request: TestNotificationRequest):
    """
    Trigger a test email and/or WhatsApp message to verify service configuration.
    """
    service = NotificationService()
    results = {}
    
    if request.email:
        success = await service.send_email(
            to=request.email,
            subject="Aetherix Test Notification",
            body="This is a test notification from the Aetherix Semantic Anomaly Engine."
        )
        results["email"] = "Sent" if success else "Failed"
        
    if request.whatsapp_number:
        success = await service.send_whatsapp(
            to=request.whatsapp_number,
            message="This is a test notification from the Aetherix Semantic Anomaly Engine."
        )
        results["whatsapp"] = "Sent" if success else "Failed"
        
    if not request.email and not request.whatsapp_number:
        raise HTTPException(status_code=400, detail="Provide either an email or a whatsapp_number")
        
    return results

from typing import Optional
