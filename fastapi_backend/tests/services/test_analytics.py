import pytest
import uuid
from datetime import datetime, timedelta
from app.services.analytics_service import AnalyticsService
from app.db.models import Reservation
from unittest.mock import AsyncMock, MagicMock

@pytest.mark.asyncio
async def test_calculate_property_baselines_with_data():
    # Mock DB session
    db_session = AsyncMock()
    
    # Mock reservations
    prop_id = uuid.uuid4()
    arrival = datetime.now() - timedelta(days=10)
    departure = arrival + timedelta(days=2) # 2 nights
    
    res = Reservation(
        id=uuid.uuid4(),
        property_id=prop_id,
        arrival_date=arrival,
        departure_date=departure,
        adults=2,
        children=1,
        status="Confirmed"
    )
    
    # Mock result
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [res]
    db_session.execute.return_value = mock_result
    
    service = AnalyticsService(db_session)
    baselines = await service.calculate_property_baselines(prop_id)
    
    assert baselines["total_reservations_analyzed"] == 1
    assert baselines["days_analyzed"] == 2
    assert baselines["avg_daily_guests"] == 3.0 # (2+1)
    # Check if days_analyzed is 2 because stay is 2 nights

@pytest.mark.asyncio
async def test_calculate_property_baselines_empty():
    db_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    db_session.execute.return_value = mock_result
    
    service = AnalyticsService(db_session)
    baselines = await service.calculate_property_baselines(uuid.uuid4())
    
    assert baselines["avg_daily_guests"] == 0
    assert baselines["total_reservations_analyzed"] == 0
