import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_async_session
from app.services.event_service import EventService
from app.schemas import LocalEventRead

router = APIRouter()

@router.get("/properties/{property_id}", response_model=List[LocalEventRead])
async def get_property_events(
    property_id: uuid.UUID,
    db: AsyncSession = Depends(get_async_session)
):
    """
    Retrieve stored local events for a property.
    """
    service = EventService(db)
    return await service.get_events(property_id)

@router.post("/properties/{property_id}/sync", response_model=List[LocalEventRead])
async def sync_property_events(
    property_id: uuid.UUID,
    db: AsyncSession = Depends(get_async_session)
):
    """
    Manually trigger an event refresh for a property.
    """
    service = EventService(db)
    events = await service.sync_property_events(property_id)
    if not events:
        # Check if property exists and has coordinates
        from sqlalchemy import select
        from app.db.models import Property
        stmt = select(Property).where(Property.id == property_id)
        res = await db.execute(stmt)
        prop = res.scalar_one_or_none()
        if not prop:
            raise HTTPException(status_code=404, detail="Property not found")
        if prop.gps_lat is None:
            raise HTTPException(status_code=400, detail="Property GPS coordinates missing")
            
    return events
