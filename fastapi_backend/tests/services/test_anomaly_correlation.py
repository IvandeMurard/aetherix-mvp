import pytest
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.anomaly_service import AnomalyService
from app.db.models import Property, Reservation, WeatherForecast, LocalEvent, Anomaly

@pytest.mark.asyncio
async def test_detect_anomalies_with_event_correlation():
    db_session = AsyncMock(spec=AsyncSession)
    prop_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    
    # 1. Mock Property
    prop = Property(id=prop_id, tenant_id=tenant_id)
    mock_prop_res = MagicMock()
    mock_prop_res.scalar_one_or_none.return_value = prop
    
    # 2. Mock Baselines (AnalyticsService)
    # We'll patch AnalyticsService.calculate_property_baselines
    baselines = {
        "avg_daily_guests": 10,
        "weekday_avg": 8,
        "weekend_avg": 15
    }
    
    # 3. Mock Future Reservations (Spike on Day 2)
    now = datetime.now()
    spike_date = (now + timedelta(days=2)).date()
    # 20 guests on a weekday (baseline is 8) -> Spike
    mock_res = Reservation(
        property_id=prop_id,
        arrival_date=datetime.combine(spike_date, datetime.min.time()),
        adults=20,
        children=0,
        status="Confirmed"
    )
    mock_res_res = MagicMock()
    mock_res_res.scalars.return_value.all.return_value = [mock_res]
    
    # 4. Mock Weather (Clear)
    mock_weather_res = MagicMock()
    mock_weather_res.scalars.return_value.all.return_value = []
    
    # 5. Mock Events (Concert on Spike Date)
    mock_event = LocalEvent(
        property_id=prop_id,
        title="Big Concert",
        start_time=datetime.combine(spike_date, datetime.min.time()),
        end_time=datetime.combine(spike_date, datetime.min.time()) + timedelta(hours=4)
    )
    mock_event_res = MagicMock()
    mock_event_res.scalars.return_value.all.return_value = [mock_event]
    
    # Setup side effects for db_session.execute
    db_session.execute.side_effect = [
        mock_res_res,      # reservations
        mock_prop_res,     # property
        mock_weather_res,  # weather
        mock_event_res     # events
    ]
    
    with patch("app.services.analytics_service.AnalyticsService.calculate_property_baselines", new_callable=AsyncMock) as mock_baseline:
        mock_baseline.return_value = baselines
        
        service = AnomalyService(db_session)
        anomalies = await service.detect_anomalies(prop_id)
        
        assert len(anomalies) > 0
        spike = next((a for a in anomalies if a.type == "Spike"), None)
        assert spike is not None
        assert "Big Concert" in spike.recommendation
        assert "Explainable Spike" in spike.recommendation

@pytest.mark.asyncio
async def test_detect_anomalies_with_weather_correlation():
    db_session = AsyncMock(spec=AsyncSession)
    prop_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    
    prop = Property(id=prop_id, tenant_id=tenant_id)
    mock_prop_res = MagicMock()
    mock_prop_res.scalar_one_or_none.return_value = prop
    
    baselines = {
        "avg_daily_guests": 10,
        "weekday_avg": 8,
        "weekend_avg": 15
    }
    
    # 3. Mock Future Reservations (Dip on Day 3)
    now = datetime.now()
    dip_date = (now + timedelta(days=3)).date()
    # 2 guests on a weekday (baseline is 8) -> Dip
    mock_res = Reservation(
        property_id=prop_id,
        arrival_date=datetime.combine(dip_date, datetime.min.time()),
        adults=2,
        children=0,
        status="Confirmed"
    )
    mock_res_res = MagicMock()
    mock_res_res.scalars.return_value.all.return_value = [mock_res]
    
    # 4. Mock Weather (Rain on Dip Date)
    mock_weather = WeatherForecast(
        property_id=prop_id,
        date=datetime.combine(dip_date, datetime.min.time()),
        condition="Rain"
    )
    mock_weather_res = MagicMock()
    mock_weather_res.scalars.return_value.all.return_value = [mock_weather]
    
    # 5. Mock Events (None)
    mock_event_res = MagicMock()
    mock_event_res.scalars.return_value.all.return_value = []
    
    db_session.execute.side_effect = [
        mock_res_res,      # reservations
        mock_prop_res,     # property
        mock_weather_res,  # weather
        mock_event_res     # events
    ]
    
    with patch("app.services.analytics_service.AnalyticsService.calculate_property_baselines", new_callable=AsyncMock) as mock_baseline:
        mock_baseline.return_value = baselines
        
        service = AnomalyService(db_session)
        anomalies = await service.detect_anomalies(prop_id)
        
        assert len(anomalies) > 0
        dip = next((a for a in anomalies if a.type == "Dip"), None)
        assert dip is not None
        assert "Weather-related Dip" in dip.recommendation
        assert "Rain" in dip.recommendation
