import uuid
from datetime import datetime, timedelta
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import Reservation, Property, Anomaly
from typing import Dict, Any, List

class AnalyticsService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def calculate_property_baselines(self, property_id: uuid.UUID) -> Dict[str, Any]:
        """
        Calculate baseline metrics for a property based on its reservations.
        - Average Daily Guests (Adults + Children)
        - Weekend vs Weekday distribution
        """
        # Fetch reservations for the last 90 days to establish baseline
        ninety_days_ago = datetime.now() - timedelta(days=90)
        
        stmt = select(Reservation).where(
            Reservation.property_id == property_id,
            Reservation.arrival_date >= ninety_days_ago,
            Reservation.status != "Canceled"
        )
        result = await self.db.execute(stmt)
        reservations = result.scalars().all()

        if not reservations:
            return {
                "avg_daily_guests": 0,
                "weekday_avg": 0,
                "weekend_avg": 0,
                "total_reservations_analyzed": 0
            }

        # Daily aggregation
        daily_counts = {}
        for res in reservations:
            # Simple logic: for each day of stay, add guests
            # Note: This is a simplification; in production we'd use a more robust
            # overlap calculation or a daily_stats table.
            curr = res.arrival_date
            while curr < res.departure_date:
                date_str = curr.date().isoformat()
                daily_counts[date_str] = daily_counts.get(date_str, 0) + (res.adults + res.children)
                curr += timedelta(days=1)

        counts = list(daily_counts.values())
        avg_guests = sum(counts) / len(counts) if counts else 0
        
        # Weekend vs Weekday (Weekend = Friday, Saturday nights)
        weekday_counts = []
        weekend_counts = []
        for date_str, count in daily_counts.items():
            dt = datetime.fromisoformat(date_str)
            if dt.weekday() in [4, 5]: # Friday=4, Saturday=5
                weekend_counts.append(count)
            else:
                weekday_counts.append(count)

        return {
            "avg_daily_guests": round(avg_guests, 1),
            "weekday_avg": round(sum(weekday_counts) / len(weekday_counts), 1) if weekday_counts else 0,
            "weekend_avg": round(sum(weekend_counts) / len(weekend_counts), 1) if weekend_counts else 0,
            "total_reservations_analyzed": len(reservations),
            "days_analyzed": len(counts)
        }

    async def get_portfolio_summary(self, tenant_id: uuid.UUID) -> Dict[str, Any]:
        """
        Aggregate metrics across all properties for a tenant.
        """
        # 1. Fetch all properties for the tenant
        prop_stmt = select(Property).where(Property.tenant_id == tenant_id)
        prop_res = await self.db.execute(prop_stmt)
        properties = prop_res.scalars().all()
        
        if not properties:
            return {
                "total_properties": 0,
                "total_revenue": 0.0,
                "avg_occupancy": 0.0,
                "total_roi_impact": 0.0,
                "property_benchmarks": []
            }

        total_properties = len(properties)
        portfolio_revenue = 0.0
        portfolio_occupancy_sum = 0.0
        property_benchmarks = []
        
        # 2. Fetch total ROI from anomalies
        roi_stmt = select(func.sum(Anomaly.estimated_roi_impact)).where(
            Anomaly.tenant_id == tenant_id,
            Anomaly.status == "Active"
        )
        roi_res = await self.db.execute(roi_stmt)
        total_roi = roi_res.scalar() or 0.0

        # 3. Calculate metrics per property
        for prop in properties:
            # We'll calculate a simple 30-day snapshot for the portfolio summary
            thirty_days_ago = datetime.now() - timedelta(days=30)
            res_stmt = select(Reservation).where(
                Reservation.property_id == prop.id,
                Reservation.arrival_date >= thirty_days_ago,
                Reservation.status != "Canceled"
            )
            res_res = await self.db.execute(res_stmt)
            res_list = res_res.scalars().all()
            
            # Simple revenue calculation (Placeholder ADR $200)
            prop_revenue = len(res_list) * 200.0 
            
            # Simple occupancy: (booked days / 30 days) * total_rooms
            # For simplicity in MVP, we'll treat each reservation as 1 room-night average
            # (In reality we'd calculate duration, but we'll stick to reservations count vs inventory for now)
            occ_rate = (len(res_list) / (30 * prop.total_rooms)) * 100 if prop.total_rooms > 0 else 0
            
            portfolio_revenue += prop_revenue
            portfolio_occupancy_sum += occ_rate
            
            property_benchmarks.append({
                "property_id": prop.id,
                "property_name": prop.name,
                "occupancy_rate": round(occ_rate, 1),
                "estimated_revenue": prop_revenue,
                "revenue_variance": 0.0 # Will calculate after portfolio avg
            })

        # 4. Calculate variances
        avg_portfolio_revenue = portfolio_revenue / total_properties
        for bench in property_benchmarks:
            if avg_portfolio_revenue > 0:
                bench["revenue_variance"] = round(((bench["estimated_revenue"] - avg_portfolio_revenue) / avg_portfolio_revenue) * 100, 1)

        return {
            "total_properties": total_properties,
            "total_revenue": round(portfolio_revenue, 2),
            "avg_occupancy": round(portfolio_occupancy_sum / total_properties, 1),
            "total_roi_impact": round(total_roi, 2),
            "property_benchmarks": property_benchmarks
        }

    async def get_weekly_roi_trends(self, tenant_id: uuid.UUID, weeks: int = 8) -> Dict[str, Any]:
        """
        Calculate ROI trends grouped by week for the last N weeks.
        """
        points = []
        now = datetime.now()
        
        # We'll calculate start dates for the last N weeks
        # Starting from the beginning of the current week (Monday)
        current_monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        
        for i in range(weeks):
            week_start = current_monday - timedelta(weeks=i)
            week_end = week_start + timedelta(days=7)
            
            stmt = select(func.sum(Anomaly.estimated_roi_impact)).where(
                Anomaly.tenant_id == tenant_id,
                Anomaly.created_at >= week_start,
                Anomaly.created_at < week_end,
                Anomaly.status != "Dismissed" # Include Active and Acknowledged
            )
            result = await self.db.execute(stmt)
            total_roi = result.scalar() or 0.0
            
            points.append({
                "week_start": week_start,
                "total_roi": round(total_roi, 2)
            })
            
        # Optional: reverse to get chronologically ascending order (oldest -> newest)
        points.reverse()
        
        return {"points": points}

    async def generate_portfolio_report_markdown(self, tenant_id: uuid.UUID) -> str:
        """
        Generate a structured markdown summary of the portfolio for reporting.
        """
        summary = await self.get_portfolio_summary(tenant_id)
        if not summary["total_properties"]:
            return "No property data available for your portfolio."
            
        report = []
        report.append(f"# Aetherix Portfolio Report — {datetime.now().strftime('%Y-%m-%d')}")
        report.append("\n## Executive Summary")
        report.append(f"- **Total Properties**: {summary['total_properties']}")
        report.append(f"- **Portfolio Revenue**: ${summary['total_revenue']:,}")
        report.append(f"- **Avg Occupancy**: {summary['avg_occupancy']}%")
        report.append(f"- **Total ROI Impact (Last 30d)**: ${summary['total_roi_impact']:,}")
        
        report.append("\n## Property Benchmarks")
        report.append("| Property | Occupancy | Est. Revenue | Revenue Variance (vs Portfolio) |")
        report.append("| :--- | :--- | :--- | :--- |")
        
        for prop in summary["property_benchmarks"]:
            var_class = "🟢" if prop["revenue_variance"] >= 0 else "🔴"
            report.append(f"| {prop['property_name']} | {prop['occupancy_rate']}% | ${prop['estimated_revenue']:,} | {var_class} {prop['revenue_variance']}% |")
            
        report.append("\n\n*This report was automatically generated based on AI-detected anomalies and manual interventions recorded in Aetherix.*")
        
        return "\n".join(report)
