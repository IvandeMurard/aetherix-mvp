import logging
import httpx
from typing import Optional
from app.config import settings

logger = logging.getLogger(__name__)

class NotificationService:
    def __init__(self):
        self.twilio_sid = settings.TWILIO_ACCOUNT_SID
        self.twilio_auth_token = settings.TWILIO_AUTH_TOKEN
        self.twilio_from = settings.TWILIO_FROM_NUMBER
        
        self.sendgrid_api_key = settings.SENDGRID_API_KEY
        self.sendgrid_from = settings.SENDGRID_FROM_EMAIL

    async def send_whatsapp(self, to: str, message: str) -> bool:
        """
        Send a WhatsApp message via Twilio.
        'to' format: 'whatsapp:+1234567890'
        """
        if not self.twilio_sid or not self.twilio_auth_token or not self.twilio_from:
            logger.info(f"[MOCK WHATSAPP] To: {to} | Message: {message}")
            return True

        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.twilio_sid}/Messages.json"
        auth = (self.twilio_sid, self.twilio_auth_token)
        data = {
            "To": to,
            "From": self.twilio_from,
            "Body": message
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(url, auth=auth, data=data)
            if response.status_code == 201:
                logger.info(f"WhatsApp sent successfully to {to}")
                return True
            else:
                logger.error(f"Failed to send WhatsApp: {response.text}")
                return False

    async def send_email(self, to: str, subject: str, body: str) -> bool:
        """
        Send an email via SendGrid.
        """
        if not self.sendgrid_api_key or not self.sendgrid_from:
            logger.info(f"[MOCK EMAIL] To: {to} | Subject: {subject} | Body: {body}")
            return True

        url = "https://api.sendgrid.com/v3/mail/send"
        headers = {
            "Authorization": f"Bearer {self.sendgrid_api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "personalizations": [{"to": [{"email": to}]}],
            "from": {"email": self.sendgrid_from},
            "subject": subject,
            "content": [{"type": "text/plain", "value": body}]
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=headers, json=payload)
            if response.status_code in [200, 201, 202]:
                logger.info(f"Email sent successfully to {to}")
                return True
            else:
                logger.error(f"Failed to send email: {response.text}")
                return False
