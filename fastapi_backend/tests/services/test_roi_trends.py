import pytest
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from app.services.analytics_service import AnalyticsService

@pytest.mark.asyncio
async def test_get_weekly_roi_trends_success():
    # Mock DB session
    db_session = MagicMock()
    db_session.execute = AsyncMock()
    
    tenant_id = uuid.uuid4()
    service = AnalyticsService(db_session)
    
    # Mock result for 8 weeks
    # For simplicity, we mock each week's query to return a different ROI
    mock_values = [100.0, 200.0, 0.0, 50.0, 150.0, 300.0, 10.0, 500.0]
    
    side_effects = []
    for val in mock_values:
        mock_result = MagicMock()
        mock_result.scalar.return_value = val
        side_effects.append(mock_result)
    
    db_session.execute.side_effect = side_effects
    
    # Call the service
    result = await service.get_weekly_roi_trends(tenant_id, weeks=8)
    
    # Assertions
    assert "points" in result
    assert len(result["points"]) == 8
    
    # Check that they are reversed (oldest first)
    # The first point in result should correspond to the 8th value in our reversed mock side_effects list
    # Wait, points.reverse() is called at the end.
    # The loop goes from current week (i=0) to oldest week (i=7).
    # points[0] is i=0 (newest), points[7] is i=7 (oldest).
    # After reverse(), points[0] is i=7 (oldest), points[7] is i=0 (newest).
    
    assert result["points"][0]["total_roi"] == 500.0 # Oldest
    assert result["points"][7]["total_roi"] == 100.0 # Newest
    
    # Check week_start distance
    p0_date = result["points"][0]["week_start"]
    p7_date = result["points"][7]["week_start"]
    delta = p7_date - p0_date
    assert delta.days == 7 * 7 # 7 weeks jump
