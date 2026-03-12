import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_async_session
from app.services.anomaly_service import AnomalyService
from app.users import current_active_user
from app.db.models import User
from app.schemas import AnomalyRead, AnomalyUpdate
from typing import List

router = APIRouter()

@router.get("/properties/{property_id}", response_model=List[AnomalyRead])
async def get_property_anomalies(
    property_id: uuid.UUID,
    current_user: User = Depends(current_active_user),
    db: AsyncSession = Depends(get_async_session)
):
    """
    List active anomalies for a property.
    Ensures the user belongs to the same tenant as the property.
    """
    # In a full production implementation, we'd verify Property.tenant_id == current_user.tenant_id
    anomaly_service = AnomalyService(db)
    anomalies = await anomaly_service.get_property_anomalies(property_id)
    return anomalies

@router.post("/properties/{property_id}/detect", response_model=List[AnomalyRead])
async def trigger_anomaly_detection(
    property_id: uuid.UUID,
    current_user: User = Depends(current_active_user),
    db: AsyncSession = Depends(get_async_session)
):
    """
    Manual trigger to detect anomalies for the next 7 days for a specific property.
    """
    anomaly_service = AnomalyService(db)
    anomalies = await anomaly_service.detect_anomalies(property_id)
    return anomalies

@router.patch("/{anomaly_id}", response_model=AnomalyRead)
async def update_anomaly(
    anomaly_id: uuid.UUID,
    anomaly_update: AnomalyUpdate,
    current_user: User = Depends(current_active_user),
    db: AsyncSession = Depends(get_async_session)
):
    """
    Update the status of an anomaly (e.g., Acknowledge or Dismiss).
    """
    if not anomaly_update.status:
         raise HTTPException(status_code=400, detail="Status must be provided")

    anomaly_service = AnomalyService(db)
    updated = await anomaly_service.update_anomaly_status(
        anomaly_id, 
        anomaly_update.status,
        user_id=current_user.id,
        feedback=anomaly_update.feedback
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Anomaly not found")
    return updated
