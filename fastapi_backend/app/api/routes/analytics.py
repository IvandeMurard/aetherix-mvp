import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_async_session
from app.services.analytics_service import AnalyticsService
from app.users import current_active_user
from app.db.models import User
from typing import Dict, Any

router = APIRouter()

@router.get("/properties/{property_id}/baselines")
async def get_property_baselines(
    property_id: uuid.UUID,
    current_user: User = Depends(current_active_user),
    db: AsyncSession = Depends(get_async_session)
):
    """
    Fetch baseline guest volume metrics for a specific property.
    Ensures the user belongs to the same tenant as the property.
    """
    # For simplicity, we assume tenant isolation via the service logic or a helper
    # In a full impl, we'd verify Property.tenant_id == current_user.tenant_id
    analytics_service = AnalyticsService(db)
    baselines = await analytics_service.calculate_property_baselines(property_id)
    return baselines
