import pytest
import uuid
from datetime import datetime, timedelta
from app.services.anomaly_service import AnomalyService
from app.db.models import Reservation, Property, Anomaly
from unittest.mock import AsyncMock, MagicMock
from sqlalchemy.ext.asyncio import AsyncSession

@pytest.fixture
def fixed_now():
    return datetime(2026, 3, 12, 12, 0, 0) # Thursday

@pytest.mark.asyncio
async def test_detect_spike_anomaly(fixed_now, monkeypatch):
    # Mock datetime.now() to be consistent
    mock_datetime = MagicMock(spec=datetime)
    mock_datetime.now.return_value = fixed_now
    monkeypatch.setattr("app.services.anomaly_service.datetime", mock_datetime)

    db_session = AsyncMock(spec=AsyncSession)
    
    prop_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    prop = Property(id=prop_id, tenant_id=tenant_id, name="Test Hotel")
    
    mock_baselines = {
        "avg_daily_guests": 10.0,
        "weekday_avg": 10.0,
        "weekend_avg": 20.0,
        "days_analyzed": 90
    }
    
    # Monday March 16th (fixed_now + 4 days)
    monday = fixed_now + timedelta(days=4)
    
    res = Reservation(
        property_id=prop_id,
        arrival_date=monday,
        adults=18,
        children=0,
        status="Confirmed"
    )
    
    service = AnomalyService(db_session)
    service.analytics_service.calculate_property_baselines = AsyncMock(return_value=mock_baselines)
    
    mock_res_result = MagicMock()
    mock_res_result.scalars.return_value.all.return_value = [res]
    
    mock_prop_result = MagicMock()
    mock_prop_result.scalar_one_or_none.return_value = prop
    
    db_session.execute.side_effect = [mock_res_result, mock_prop_result]
    
    anomalies = await service.detect_anomalies(prop_id)
    
    # Debug: see what was detected if it's not 1
    if len(anomalies) != 1:
        for a in anomalies:
            print(f"Detected: {a.type} on {a.date} actual={a.actual_value} baseline={a.baseline_value}")

    assert len(anomalies) == 1
    assert anomalies[0].type == "Spike"
    assert anomalies[0].actual_value == 18.0
    assert anomalies[0].severity == "High"

@pytest.mark.asyncio
async def test_detect_no_anomaly(fixed_now, monkeypatch):
    mock_datetime = MagicMock(spec=datetime)
    mock_datetime.now.return_value = fixed_now
    monkeypatch.setattr("app.services.anomaly_service.datetime", mock_datetime)

    db_session = AsyncMock(spec=AsyncSession)
    prop_id = uuid.uuid4()
    
    mock_baselines = {
        "avg_daily_guests": 10.0,
        "weekday_avg": 10.0,
        "weekend_avg": 20.0
    }
    
    monday = fixed_now + timedelta(days=4)
    # 11 guests on Monday. Baseline 10. 10% deviation.
    res = Reservation(property_id=prop_id, arrival_date=monday, adults=11, children=0, status="Confirmed")
    
    service = AnomalyService(db_session)
    service.analytics_service.calculate_property_baselines = AsyncMock(return_value=mock_baselines)
    
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [res]
    mock_prop_result = MagicMock()
    mock_prop_result.scalar_one_or_none.return_value = MagicMock(tenant_id=uuid.uuid4())
    
    db_session.execute.side_effect = [mock_result, mock_prop_result]
    
    anomalies = await service.detect_anomalies(prop_id)
    assert len(anomalies) == 0
