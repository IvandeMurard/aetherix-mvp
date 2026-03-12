import pytest
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.analytics_service import AnalyticsService
from app.services.report_service import ReportService

@pytest.mark.asyncio
async def test_generate_portfolio_report_markdown():
    db_session = MagicMock()
    service = AnalyticsService(db_session)
    
    # Mock portfolio summary
    mock_summary = {
        "total_properties": 2,
        "total_revenue": 10000.0,
        "avg_occupancy": 75.0,
        "total_roi_impact": 1500.0,
        "property_benchmarks": [
            {
                "property_id": uuid.uuid4(),
                "property_name": "Hotel Alpha",
                "occupancy_rate": 80.0,
                "estimated_revenue": 6000.0,
                "revenue_variance": 10
            },
            {
                "property_id": uuid.uuid4(),
                "property_name": "Hotel Beta",
                "occupancy_rate": 70.0,
                "estimated_revenue": 4000.0,
                "revenue_variance": -10
            }
        ]
    }
    
    with patch.object(AnalyticsService, 'get_portfolio_summary', return_value=mock_summary):
        report = await service.generate_portfolio_report_markdown(uuid.uuid4())
        
        assert "# Aetherix Portfolio Report" in report
        assert "**Total Properties**: 2" in report
        assert "**Portfolio Revenue**: $10,000.0" in report
        assert "Hotel Alpha" in report
        assert "Hotel Beta" in report
        assert "🟢" in report # Variance indicator
        assert "🔴" in report

@pytest.mark.asyncio
async def test_report_service_send_email():
    db_session = MagicMock()
    user = MagicMock()
    user.email = "test@example.com"
    user.tenant_id = uuid.uuid4()
    user.company_name = "Test Co"
    
    report_service = ReportService(db_session)
    
    mock_markdown = "# Test Report"
    
    with patch.object(AnalyticsService, 'generate_portfolio_report_markdown', return_value=mock_markdown):
        with patch.object(report_service.notification_service, 'send_email', return_value=True) as mock_send:
            success = await report_service.send_portfolio_email_report(user)
            
            assert success is True
            mock_send.assert_called_once()
            assert mock_send.call_args[1]["to"] == "test@example.com"
            assert "# Test Report" in mock_send.call_args[1]["body"]
