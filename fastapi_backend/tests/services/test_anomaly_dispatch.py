import pytest
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.anomaly_service import AnomalyService
from app.db.models import Property, Reservation, User, Anomaly

@pytest.mark.asyncio
async def test_detect_anomalies_triggers_dispatch():
    db_session = AsyncMock(spec=AsyncSession)
    prop_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    
    # 1. Mock Property
    prop = Property(id=prop_id, tenant_id=tenant_id, name="Test Hotel")
    mock_prop_res = MagicMock()
    mock_prop_res.scalar_one_or_none.return_value = prop
    
    # 2. Mock User (Recipient)
    user = User(tenant_id=tenant_id)
    user.email = "manager@example.com"
    mock_user_res = MagicMock()
    mock_user_res.scalar_one_or_none.return_value = user
    
    # 3. Mock Baselines
    baselines = {
        "avg_daily_guests": 10,
        "weekday_avg": 8,
        "weekend_avg": 15
    }
    
    # 4. Mock Future Reservations (Spike on Day 2)
    now = datetime.now()
    spike_date = (now + timedelta(days=2)).date()
    mock_res = Reservation(
        property_id=prop_id,
        arrival_date=datetime.combine(spike_date, datetime.min.time()),
        adults=25, # Spike
        children=0,
        status="Confirmed"
    )
    mock_res_res = MagicMock()
    mock_res_res.scalars.return_value.all.return_value = [mock_res]
    
    # Mock execute results for:
    # 1. reservations
    # 2. property (in detect)
    # 3. weather
    # 4. events
    # 5. property (in dispatch)
    # 6. user (in dispatch)
    db_session.execute.side_effect = [
        mock_res_res,      # reservations
        mock_prop_res,     # property (lookup in detect)
        MagicMock(scalars=lambda: MagicMock(all=lambda: [])), # weather
        MagicMock(scalars=lambda: MagicMock(all=lambda: [])), # events
        mock_prop_res,     # property (lookup in dispatch)
        mock_user_res      # user (lookup in dispatch)
    ]
    
    with patch("app.services.analytics_service.AnalyticsService.calculate_property_baselines", new_callable=AsyncMock) as mock_baseline, \
         patch("app.services.notification_service.NotificationService.send_email", new_callable=AsyncMock) as mock_email, \
         patch("app.services.notification_service.NotificationService.send_whatsapp", new_callable=AsyncMock) as mock_whatsapp:
        
        mock_baseline.return_value = baselines
        mock_email.return_value = True
        mock_whatsapp.return_value = True
        
        service = AnomalyService(db_session)
        anomalies = await service.detect_anomalies(prop_id)
        
        assert len(anomalies) > 0
        assert mock_email.called
        assert mock_whatsapp.called
        
        # Verify message content
        call_args = mock_email.call_args[1]
        assert "manager@example.com" == call_args["to"]
        assert "Aetherix Alert" in call_args["subject"]
        assert "Test Hotel" in call_args["body"]
        assert "Spike" in call_args["body"]
