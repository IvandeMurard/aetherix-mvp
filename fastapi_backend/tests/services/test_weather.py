import pytest
import uuid
from datetime import datetime, date
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.weather_service import WeatherService
from app.db.models import Property, WeatherForecast

@pytest.mark.asyncio
async def test_sync_property_weather_mock_fallback():
    db_session = AsyncMock(spec=AsyncSession)
    prop_id = uuid.uuid4()
    
    # Mock property coordinates
    prop = Property(id=prop_id, gps_lat=52.52, gps_lng=13.405)
    mock_prop_result = MagicMock()
    mock_prop_result.scalar_one_or_none.return_value = prop
    
    db_session.execute.side_effect = [mock_prop_result, None] # One for select, one for delete
    
    service = WeatherService(db_session)
    # Ensure no API key to trigger mock fallback
    service.api_key = None
    
    forecasts = await service.sync_property_weather(prop_id)
    
    assert len(forecasts) == 5
    assert forecasts[0].property_id == prop_id
    assert forecasts[0].temp_max == 20.0
    assert db_session.commit.called

@pytest.mark.asyncio
async def test_get_forecast():
    db_session = AsyncMock(spec=AsyncSession)
    prop_id = uuid.uuid4()
    
    mock_forecast = WeatherForecast(
        property_id=prop_id,
        date=datetime.now(),
        temp_max=25.0,
        temp_min=15.0,
        condition="Sunny",
        precipitation_prob=0.0
    )
    
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [mock_forecast]
    db_session.execute.return_value = mock_result
    
    service = WeatherService(db_session)
    forecasts = await service.get_forecast(prop_id)
    
    assert len(forecasts) == 1
    assert forecasts[0].condition == "Sunny"
