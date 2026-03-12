import pytest
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from app.services.analytics_service import AnalyticsService

@pytest.mark.asyncio
async def test_get_portfolio_summary_success():
    db = AsyncMock()
    service = AnalyticsService(db)
    tenant_id = uuid.uuid4()
    
    # 1. Mock Properties
    prop1 = MagicMock()
    prop1.id = uuid.uuid4()
    prop1.name = "Property A"
    prop1.total_rooms = 100
    
    prop2 = MagicMock()
    prop2.id = uuid.uuid4()
    prop2.name = "Property B"
    prop2.total_rooms = 50
    
    # 2. Mock Reservations for Prop A (30 res) -> $6000 revenue
    # Mock Reservations for Prop B (10 res) -> $2000 revenue
    # Total Portfolio Revenue = $8000. Avg = $4000.
    
    # Mock Anomalies (ROI = $500)
    
    # We need to mock the multiple db executes in the loop
    # Call 1: Properties
    # Call 2: Total ROI
    # Call 3: Reservations for Prop A
    # Call 4: Reservations for Prop B
    
    mock_properties = MagicMock()
    mock_properties.scalars.return_value.all.return_value = [prop1, prop2]
    
    mock_roi = MagicMock()
    mock_roi.scalar.return_value = 500.0
    
    mock_res_a = MagicMock()
    mock_res_a.scalars.return_value.all.return_value = [MagicMock()] * 30
    
    mock_res_b = MagicMock()
    mock_res_b.scalars.return_value.all.return_value = [MagicMock()] * 10
    
    db.execute.side_effect = [mock_properties, mock_roi, mock_res_a, mock_res_b]
    
    summary = await service.get_portfolio_summary(tenant_id)
    
    assert summary["total_properties"] == 2
    assert summary["total_revenue"] == 8000.0
    assert summary["total_roi_impact"] == 500.0
    
    # Occupancy A: 30 / (30 * 100) * 100 = 1%
    # Occupancy B: 10 / (30 * 50) * 100 = 0.66%
    # Avg = (1 + 0.66) / 2 = 0.83% -> rounded to 0.8
    assert summary["avg_occupancy"] >= 0.8
    
    # Variances:
    # Prop A: (6000 - 4000) / 4000 = +50%
    # Prop B: (2000 - 4000) / 4000 = -50%
    bench_a = next(b for b in summary["property_benchmarks"] if b["property_name"] == "Property A")
    bench_b = next(b for b in summary["property_benchmarks"] if b["property_name"] == "Property B")
    
    assert bench_a["revenue_variance"] == 50.0
    assert bench_b["revenue_variance"] == -50.0
