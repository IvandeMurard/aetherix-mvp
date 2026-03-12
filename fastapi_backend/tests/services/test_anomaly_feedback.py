import pytest
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.anomaly_service import AnomalyService
from app.db.models import Anomaly

@pytest.mark.asyncio
async def test_update_anomaly_status_with_audit():
    db_session = AsyncMock(spec=AsyncSession)
    anomaly_id = uuid.uuid4()
    user_id = uuid.uuid4()
    
    # Mock existing anomaly
    anomaly = Anomaly(
        id=anomaly_id,
        status="Active",
        type="Spike",
        date=datetime.now(),
        baseline_value=10,
        actual_value=20,
        severity="High",
        tenant_id=uuid.uuid4(),
        property_id=uuid.uuid4()
    )
    
    mock_res = MagicMock()
    mock_res.scalar_one_or_none.return_value = anomaly
    db_session.execute.return_value = mock_res
    
    service = AnomalyService(db_session)
    updated = await service.update_anomaly_status(
        anomaly_id, 
        status="Acknowledged", 
        user_id=user_id,
        feedback="Increasing staffing as recommended"
    )
    
    assert updated is not None
    assert updated.status == "Acknowledged"
    assert updated.acknowledged_by_id == user_id
    assert updated.feedback == "Increasing staffing as recommended"
    assert db_session.commit.called
