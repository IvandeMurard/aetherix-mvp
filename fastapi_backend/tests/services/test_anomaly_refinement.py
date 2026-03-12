import pytest
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.anomaly_service import AnomalyService
from app.db.models import Property, User, Anomaly, Reservation

@pytest.mark.asyncio
async def test_anomaly_refinement_logic():
    db_session = AsyncMock(spec=AsyncSession)
    prop_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    
    # 1. Mock Property & User
    prop = Property(id=prop_id, tenant_id=tenant_id, name="Smart Hotel")
    mock_prop_res = MagicMock()
    mock_prop_res.scalar_one_or_none.return_value = prop
    
    user = User(tenant_id=tenant_id, email="manager@smart.com")
    mock_user_res = MagicMock()
    mock_user_res.scalar_one_or_none.return_value = user

    # 2. Mock Baselines (ADR is 200)
    baselines = {
        "avg_daily_guests": 10,
        "weekday_avg": 10,
        "weekend_avg": 10
    }
    
    # 3. Simulate a Spike (30 guests vs 10 baseline = +20 guests)
    res = Reservation(
        property_id=prop_id,
        arrival_date=datetime.now() + timedelta(days=2),
        adults=30,
        status="Confirmed"
    )
    mock_res_res = MagicMock()
    mock_res_res.scalars.return_value.all.return_value = [res]
    
    # Execute cycle:
    # 1. reservations
    # 2. property (detect)
    # 3. weather
    # 4. events
    # 5-11. get_adapted_threshold (7 calls)
    # 12. property (dispatch)
    # 13. user (dispatch)
    empty_res = MagicMock(scalars=lambda: MagicMock(all=lambda: []))
    db_session.execute.side_effect = [
        mock_res_res,      # 1
        mock_prop_res,     # 2
        empty_res,         # 3
        empty_res,         # 4
        empty_res, empty_res, empty_res, empty_res, empty_res, empty_res, empty_res, # 5-11
        mock_prop_res,     # 12
        mock_user_res      # 13
    ]
    
    with patch("app.services.analytics_service.AnalyticsService.calculate_property_baselines", new_callable=AsyncMock) as mock_b, \
         patch("app.services.notification_service.NotificationService.send_email", new_callable=AsyncMock):
        
        mock_b.return_value = baselines
        service = AnomalyService(db_session)
        anomalies = await service.detect_anomalies(prop_id)
        
        assert len(anomalies) > 0
        spike = anomalies[0]
        
        # Verify ROI (20 guests * $200 = $4000)
        assert spike.estimated_roi_impact == 4000.0
        
        # Verify Staffing (20 guests / 20 = 1 extra staff)
        assert "Add 1 extra staff" in spike.recommendation
        assert "ROI impact: $4,000" in spike.recommendation

@pytest.mark.asyncio
async def test_learning_loop_threshold_adaptation():
    db_session = AsyncMock(spec=AsyncSession)
    prop_id = uuid.uuid4()
    
    # Simulate 6 dismissals in the last 30 days
    mock_dismissals = [MagicMock() for _ in range(6)]
    mock_res = MagicMock()
    mock_res.scalars.return_value.all.return_value = mock_dismissals
    db_session.execute.return_value = mock_res
    
    service = AnomalyService(db_session)
    base_threshold = 0.20
    
    # 6 dismissals = 2 cycles of 3 = +40% (multiplier 1.4)
    adapted = await service.get_adapted_threshold(prop_id, "Spike", base_threshold)
    
    assert adapted == pytest.approx(0.28) # 0.20 * 1.4
