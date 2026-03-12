import uuid
from datetime import datetime, timedelta
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import Reservation, Anomaly, Property
from app.services.analytics_service import AnalyticsService
from app.services.llm_service import LLMService
from typing import List, Optional

class AnomalyService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.analytics_service = AnalyticsService(db)
        self.llm_service = LLMService()

    async def detect_anomalies(self, property_id: uuid.UUID) -> List[Anomaly]:
        """
        Detect demand anomalies for the next 7 days for a given property.
        Compares upcoming guest volume against historical baselines and correlates with weather/events.
        """
        from app.db.models import WeatherForecast, LocalEvent
        
        # 1. Fetch baselines for the property
        baselines = await self.analytics_service.calculate_property_baselines(property_id)
        if not baselines or baselines.get("avg_daily_guests") == 0:
            return []

        # 2. Fetch future reservations (next 7 days)
        now = datetime.now()
        one_week_later = now + timedelta(days=7)
        
        stmt = select(Reservation).where(
            Reservation.property_id == property_id,
            Reservation.arrival_date >= now.date(),
            Reservation.arrival_date <= one_week_later.date(),
            Reservation.status != "Canceled"
        )
        result = await self.db.execute(stmt)
        reservations = result.scalars().all()

        # 3. Aggregate future counts per day
        future_counts = {}
        for res in reservations:
            date_str = res.arrival_date.date().isoformat()
            adults = res.adults or 0
            children = res.children or 0
            future_counts[date_str] = future_counts.get(date_str, 0) + (adults + children)

        # 4. Fetch property context
        prop_stmt = select(Property).where(Property.id == property_id)
        prop_res = await self.db.execute(prop_stmt)
        prop = prop_res.scalar_one_or_none()
        if not prop:
            return []
        
        tenant_id = prop.tenant_id

        # 5. Fetch external data for correlation
        weather_stmt = select(WeatherForecast).where(
            WeatherForecast.property_id == property_id,
            WeatherForecast.date >= now.date(),
            WeatherForecast.date <= one_week_later.date()
        )
        weather_res = await self.db.execute(weather_stmt)
        weather_data = {w.date.date().isoformat(): w for w in weather_res.scalars().all()}

        events_stmt = select(LocalEvent).where(
            LocalEvent.property_id == property_id,
            LocalEvent.start_time >= now,
            LocalEvent.start_time <= one_week_later
        )
        events_res = await self.db.execute(events_stmt)
        events_data = {}
        for ev in events_res.scalars().all():
            date_str = ev.start_time.date().isoformat()
            if date_str not in events_data:
                events_data[date_str] = []
            events_data[date_str].append(ev)

        # 6. Compare against baselines and correlate
        detected_anomalies = []
        for i in range(1, 8):
            day = now + timedelta(days=i)
            day_str = day.date().isoformat()
            actual = future_counts.get(day_str, 0)
            
            # Determine baseline for this day
            is_weekend = day.weekday() in [4, 5]
            baseline = baselines["weekend_avg"] if is_weekend else baselines["weekday_avg"]
            
            if baseline == 0:
                continue

            # Story 4.4: Learning Loop (Adapted Thresholds)
            type_ = "Spike" if actual > baseline else "Dip"
            base_threshold = 0.20
            adapted_threshold = await self.get_adapted_threshold(property_id, type_, base_threshold)
            
            deviation = (actual - baseline) / baseline
            
            if abs(deviation) > adapted_threshold:
                if type_ == "Dip" and actual == 0:
                    continue
                    
                severity = "High" if abs(deviation) > (adapted_threshold * 2.5) else "Medium"
                
                # Semantic Correlation
                context_msg = ""
                if type_ == "Spike":
                    day_events = events_data.get(day_str, [])
                    if day_events:
                        event_titles = ", ".join([f"'{e.title}'" for e in day_events])
                        context_msg = f"Explainable Spike: Correlates with {event_titles}."
                    else:
                        context_msg = "Unexpected Spike: No major local events detected."
                else: # Dip
                    day_weather = weather_data.get(day_str)
                    if day_weather and day_weather.condition in ["Rain", "Snow", "Thunderstorm"]:
                        context_msg = f"Weather-related Dip: {day_weather.condition} forecast might reduce walk-ins."
                    else:
                        context_msg = "Unexpected Dip: Check for inventory blocks or system issues."

                # Story 3.3c: Staffing Recommendation
                staff_delta = round(abs(actual - baseline) / 20)
                staffing_msg = ""
                if type_ == "Spike" and staff_delta > 0:
                    staffing_msg = f"Recommendation: Add {staff_delta} extra staff members to handle peak load."
                elif type_ == "Dip" and staff_delta > 0:
                    staffing_msg = f"Recommendation: Consider reducing staff by {staff_delta} to optimize labor costs."

                roi_impact = abs(actual - baseline) * 200.0
                
                # Story 5.2: LLM Explainability Receipt
                receipt_data = {
                    "date": day_str,
                    "type": type_,
                    "actual_value": actual,
                    "baseline_value": baseline,
                    "estimated_roi_impact": roi_impact,
                    "weather_summary": context_msg if "Weather" in context_msg else "N/A",
                    "events_summary": context_msg if "Spike" in context_msg else "None identified"
                }
                narrative_receipt = await self.llm_service.generate_anomaly_receipt(receipt_data)
                
                recommendation = f"{context_msg} {staffing_msg} Estimated ROI impact: ${roi_impact:,.0f}."

                new_anomaly = Anomaly(
                    tenant_id=tenant_id,
                    property_id=property_id,
                    type=type_,
                    date=day,
                    baseline_value=baseline,
                    actual_value=actual,
                    severity=severity,
                    recommendation=recommendation,
                    reasoning=narrative_receipt,
                    estimated_roi_impact=roi_impact,
                    status="Active"
                )
                
                self.db.add(new_anomaly)
                detected_anomalies.append(new_anomaly)

        await self.db.commit()
        
        # 7. Dispatch notifications for new anomalies
        if detected_anomalies:
            await self._dispatch_notifications(property_id, detected_anomalies)
            
        return detected_anomalies

    async def get_adapted_threshold(self, property_id: uuid.UUID, type_: str, base_threshold: float) -> float:
        """
        Learning Loop: Adjust sensitivity based on historic user feedback (Story 4.4).
        If too many 'Dismissed' alerts, increase threshold to reduce noise.
        """
        # Count dismissals in last 30 days
        thirty_days_ago = datetime.now() - timedelta(days=30)
        stmt = select(Anomaly).where(
            Anomaly.property_id == property_id,
            Anomaly.type == type_,
            Anomaly.status == "Dismissed",
            Anomaly.updated_at >= thirty_days_ago
        )
        res = await self.db.execute(stmt)
        dismissals = len(res.scalars().all())
        
        # Every 3 dismissals = +20% noise floor
        multiplier = 1.0 + (min(dismissals // 3, 5) * 0.2)
        return base_threshold * multiplier

    async def _dispatch_notifications(self, property_id: uuid.UUID, anomalies: List[Anomaly]):
        """
        Send push notifications (WhatsApp/Email) for significant anomalies.
        """
        from app.services.notification_service import NotificationService
        from app.db.models import User, Property
        
        # Get property and tenant users
        prop_stmt = select(Property).where(Property.id == property_id)
        prop_res = await self.db.execute(prop_stmt)
        prop = prop_res.scalar_one_or_none()
        if not prop:
            return

        # Fetch at least one user for this tenant to notify
        user_stmt = select(User).where(User.tenant_id == prop.tenant_id).limit(1)
        user_res = await self.db.execute(user_stmt)
        user = user_res.scalar_one_or_none()
        if not user or not user.email:
            return

        notification_service = NotificationService()
        
        for anomaly in anomalies:
            # We notify for all Spikes and High severity Dips
            if anomaly.type == "Spike" or (anomaly.type == "Dip" and anomaly.severity == "High"):
                date_str = anomaly.date.date().isoformat()
                
                # Format message
                subject = f"🚨 Aetherix Alert: {anomaly.type} detected for {prop.name}"
                message = (
                    f"🚨 Aetherix Alert: {anomaly.type} detected on {date_str} for {prop.name}.\n\n"
                    f"Insight: {anomaly.recommendation}"
                )
                
                # Send Email
                await notification_service.send_email(
                    to=user.email,
                    subject=subject,
                    body=message
                )
                
                # Send WhatsApp (if possible - for MVP we'll log/mock if no phone is stored)
                # In a real app, User model would have a phone field.
                # For now, we use a placeholder or log.
                await notification_service.send_whatsapp(
                    to="whatsapp:+1234567890", # Placeholder or fetched from User if available
                    message=message
                )

    async def get_property_anomalies(self, property_id: uuid.UUID) -> List[Anomaly]:
        """
        List active anomalies for a property.
        """
        stmt = select(Anomaly).where(
            Anomaly.property_id == property_id,
            Anomaly.status == "Active"
        ).order_by(Anomaly.date.asc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def update_anomaly_status(
        self, 
        anomaly_id: uuid.UUID, 
        status: str, 
        user_id: Optional[uuid.UUID] = None,
        feedback: Optional[str] = None
    ) -> Optional[Anomaly]:
        """
        Acknowledge or dismiss an anomaly with audit info.
        """
        stmt = select(Anomaly).where(Anomaly.id == anomaly_id)
        result = await self.db.execute(stmt)
        anomaly = result.scalar_one_or_none()
        if anomaly:
            anomaly.status = status
            if user_id:
                anomaly.acknowledged_by_id = user_id
            if feedback:
                anomaly.feedback = feedback
            await self.db.commit()
            await self.db.refresh(anomaly)
        return anomaly
