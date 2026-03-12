import uuid
import httpx
from datetime import datetime, timedelta
from typing import List, Optional
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import Property, LocalEvent
from app.config import settings

class EventService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.api_key = settings.PREDICTHQ_API_KEY

    async def sync_property_events(self, property_id: uuid.UUID) -> List[LocalEvent]:
        """
        Fetch events within a 10km radius from PredictHQ and store them.
        """
        if not self.api_key:
            return await self._get_mock_events(property_id)

        # 1. Get property coordinates
        stmt = select(Property).where(Property.id == property_id)
        result = await self.db.execute(stmt)
        prop = result.scalar_one_or_none()
        
        if not prop or prop.gps_lat is None or prop.gps_lng is None:
            return []

        # 2. Fetch from PredictHQ
        # Radius is in meters (10km = 10000)
        # We fetch for the next 30 days
        start_date = datetime.now().date()
        end_date = start_date + timedelta(days=30)
        
        url = "https://api.predicthq.com/v1/events/"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json"
        }
        params = {
            "within": f"10km@{prop.gps_lat},{prop.gps_lng}",
            "active.gte": start_date.isoformat(),
            "active.lte": end_date.isoformat(),
            "limit": 50,
            "sort": "rank"
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers, params=params)
            if response.status_code != 200:
                # Fallback to mock for testing if key is invalid
                return await self._get_mock_events(property_id)
            
            data = response.json()

        # 3. Clear existing events for this property
        del_stmt = delete(LocalEvent).where(LocalEvent.property_id == property_id)
        await self.db.execute(del_stmt)

        # 4. Save new events
        new_events = []
        for item in data.get("results", []):
            event = LocalEvent(
                property_id=property_id,
                external_id=item["id"],
                title=item["title"],
                category=item["category"],
                start_time=datetime.fromisoformat(item["start"].replace("Z", "+00:00")),
                end_time=datetime.fromisoformat(item["end"].replace("Z", "+00:00")),
                rank=item.get("rank", 0),
                attendance=item.get("phq_attendance", 0)
            )
            self.db.add(event)
            new_events.append(event)

        await self.db.commit()
        return new_events

    async def get_events(self, property_id: uuid.UUID) -> List[LocalEvent]:
        """
        Get stored events for a property.
        """
        stmt = select(LocalEvent).where(
            LocalEvent.property_id == property_id
        ).order_by(LocalEvent.start_time.asc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def _get_mock_events(self, property_id: uuid.UUID) -> List[LocalEvent]:
        """
        Generated mock events for demonstration.
        """
        # Clear existing
        del_stmt = delete(LocalEvent).where(LocalEvent.property_id == property_id)
        await self.db.execute(del_stmt)

        now = datetime.now()
        events_data = [
            {"title": "Summer Festival", "category": "festivals", "offset": 2, "rank": 80, "attendance": 5000},
            {"title": "Tech Conference", "category": "conferences", "offset": 5, "rank": 70, "attendance": 1200},
            {"title": "Local Farmers Market", "category": "community", "offset": 1, "rank": 40, "attendance": 300},
            {"title": "Premier League Match", "category": "sports", "offset": 7, "rank": 95, "attendance": 45000},
        ]
        
        new_events = []
        for i, data in enumerate(events_data):
            start = now + timedelta(days=data["offset"])
            event = LocalEvent(
                property_id=property_id,
                external_id=f"mock-phq-{i}",
                title=data["title"],
                category=data["category"],
                start_time=start,
                end_time=start + timedelta(hours=4),
                rank=data["rank"],
                attendance=data["attendance"]
            )
            self.db.add(event)
            new_events.append(event)
        
        await self.db.commit()
        return new_events
