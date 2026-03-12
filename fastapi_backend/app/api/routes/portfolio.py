from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_async_session
from app.services.analytics_service import AnalyticsService
from app.services.report_service import ReportService
from app.schemas import PortfolioSummary, ROITrend
from app.users import current_active_user
from app.db.models import User
from typing import Dict, Any, List
from fastapi.responses import StreamingResponse
import io
import csv

router = APIRouter()

@router.get("/summary", response_model=PortfolioSummary)
async def get_portfolio_summary(
    db: AsyncSession = Depends(get_async_session),
    current_user: User = Depends(current_active_user)
) -> Dict[str, Any]:
    """
    Retrieve aggregated portfolio metrics and benchmarks for the current tenant.
    """
    analytics_service = AnalyticsService(db)
    summary = await analytics_service.get_portfolio_summary(current_user.tenant_id)
    
    if not summary["total_properties"]:
        # We don't error, just return empty summary
        return summary
        
    return summary

@router.get("/roi-trends", response_model=ROITrend)
async def get_roi_trends(
    weeks: int = 8,
    db: AsyncSession = Depends(get_async_session),
    current_user: User = Depends(current_active_user)
) -> Dict[str, Any]:
    """
    Retrieve weekly ROI impact trends for the current tenant.
    """
    analytics_service = AnalyticsService(db)
    return await analytics_service.get_weekly_roi_trends(current_user.tenant_id, weeks)

@router.post("/report/trigger")
async def trigger_portfolio_report(
    db: AsyncSession = Depends(get_async_session),
    current_user: User = Depends(current_active_user)
) -> Dict[str, str]:
    """
    Manually trigger a portfolio summary report email.
    """
    report_service = ReportService(db)
    success = await report_service.send_portfolio_email_report(current_user)
    
    if success:
        return {"message": "Portfolio report sent successfully"}
    else:
        raise HTTPException(status_code=500, detail="Failed to send portfolio report")

@router.get("/export/csv")
async def export_portfolio_csv(
    db: AsyncSession = Depends(get_async_session),
    current_user: User = Depends(current_active_user)
):
    """
    Export portfolio benchmarks to CSV for external BI tool integration.
    """
    analytics_service = AnalyticsService(db)
    summary = await analytics_service.get_portfolio_summary(current_user.tenant_id)
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow(["Property ID", "Property Name", "Occupancy Rate (%)", "Estimated Revenue ($)", "Revenue Variance (%)"])
    
    # Write property data
    for prop in summary["property_benchmarks"]:
        writer.writerow([
            prop["property_id"],
            prop["property_name"],
            prop["occupancy_rate"],
            prop["estimated_revenue"],
            prop["revenue_variance"]
        ])
    
    output.seek(0)
    
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=aetherix_portfolio_export_{current_user.tenant_id}.csv"}
    )
