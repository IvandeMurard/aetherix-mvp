import logging
import uuid
from typing import Optional
from app.services.analytics_service import AnalyticsService
from app.services.notification_service import NotificationService
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import User
from sqlalchemy import select

logger = logging.getLogger(__name__)

class ReportService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.analytics_service = AnalyticsService(db)
        self.notification_service = NotificationService()

    async def send_portfolio_email_report(self, user: User) -> bool:
        """
        Generates and sends the portfolio report to a specific user.
        """
        try:
            report_content = await self.analytics_service.generate_portfolio_report_markdown(user.tenant_id)
            
            subject = f"Aetherix Portfolio Summary: {user.company_name or 'Your Workspace'}"
            
            # For SendGrid, we'll keep it simple as plain text/markdown for now
            return await self.notification_service.send_email(
                to=user.email,
                subject=subject,
                body=report_content
            )
        except Exception as e:
            logger.error(f"Failed to send portfolio email: {str(e)}")
            return False
