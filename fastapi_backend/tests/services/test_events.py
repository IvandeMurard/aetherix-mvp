import pytest
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.event_service import EventService
from app.db.models import Property, LocalEvent

@pytest.mark.asyncio
async def test_sync_property_events_mock_fallback():
    db_session = AsyncMock(spec=AsyncSession)
    prop_id = uuid.uuid4()
    
    # Mock property coordinates
    prop = Property(id=prop_id, gps_lat=52.52, gps_lng=13.405)
    mock_prop_result = MagicMock()
    mock_prop_result.scalar_one_or_none.return_value = prop
    
    db_session.execute.side_effect = [mock_prop_result, None] # One for select, one for delete
    
    service = EventService(db_session)
    # Ensure no API key to trigger mock fallback
    service.api_key = None
    
    events = await service.sync_property_events(prop_id)
    
    assert len(events) == 4
    assert events[0].property_id == prop_id
    assert events[0].title == "Summer Festival"
    assert db_session.commit.called

@pytest.mark.asyncio
async def test_get_events():
    db_session = AsyncMock(spec=AsyncSession)
    prop_id = uuid.uuid4()
    
    mock_event = LocalEvent(
        property_id=prop_id,
        external_id="ext-123",
        title="Big Concert",
        category="concerts",
        start_time=datetime.now(),
        end_time=datetime.now() + timedelta(hours=3),
        rank=90,
        attendance=10000
    )
    
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [mock_event]
    db_session.execute.return_value = mock_result
    
    service = EventService(db_session)
    events = await service.get_events(prop_id)
    
    assert len(events) == 1
    assert events[0].title == "Big Concert"
