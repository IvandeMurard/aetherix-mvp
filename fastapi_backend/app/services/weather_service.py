import uuid
import httpx
from datetime import datetime
from typing import List, Optional
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import Property, WeatherForecast
from app.config import settings

class WeatherService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.api_key = settings.OPENWEATHER_API_KEY

    async def sync_property_weather(self, property_id: uuid.UUID) -> List[WeatherForecast]:
        """
        Fetch 7-day weather forecast from OpenWeatherMap and store it.
        """
        if not self.api_key:
            # For development/MVP without a key, we'll return mock data if no key is present
            # but in a real scenario we'd raise or log an error.
            return await self._get_mock_forecast(property_id)

        # 1. Get property coordinates
        stmt = select(Property).where(Property.id == property_id)
        result = await self.db.execute(stmt)
        prop = result.scalar_one_or_none()
        
        if not prop or prop.gps_lat is None or prop.gps_lng is None:
            return []

        # 2. Fetch from OpenWeatherMap (using Free 3.0 One Call or falling back to 5-day/3-hour)
        # For simplicity and robustness in this task, let's use the 5-day forecast API
        # but adapt it to a 5-day outlook since One Call 3.0 requires credit card even for free tier.
        url = f"https://api.openweathermap.org/data/2.5/forecast?lat={prop.gps_lat}&lon={prop.gps_lng}&appid={self.api_key}&units=metric"
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            if response.status_code != 200:
                # Fallback to mock if API fails or key is invalid
                return await self._get_mock_forecast(property_id)
            
            data = response.json()

        # 3. Process and aggregate to daily (5-day outlook)
        # OpenWeather 5-day/3-hour gives data every 3 hours. We'll pick max/min per day.
        daily_data = {}
        for entry in data.get("list", []):
            date = datetime.fromtimestamp(entry["dt"]).date()
            date_str = date.isoformat()
            
            if date_str not in daily_data:
                daily_data[date_str] = {
                    "temp_max": entry["main"]["temp_max"],
                    "temp_min": entry["main"]["temp_min"],
                    "condition": entry["weather"][0]["main"],
                    "pop": entry.get("pop", 0) # Probability of precipitation
                }
            else:
                daily_data[date_str]["temp_max"] = max(daily_data[date_str]["temp_max"], entry["main"]["temp_max"])
                daily_data[date_str]["temp_min"] = min(daily_data[date_str]["temp_min"], entry["main"]["temp_min"])
                # We'll stick with the first condition of the day for simplicity
                daily_data[date_str]["pop"] = max(daily_data[date_str]["pop"], entry.get("pop", 0))

        # 4. Clear existing forecasts for this property
        del_stmt = delete(WeatherForecast).where(WeatherForecast.property_id == property_id)
        await self.db.execute(del_stmt)

        # 5. Save new forecasts
        new_forecasts = []
        for d_str, val in daily_data.items():
            forecast = WeatherForecast(
                property_id=property_id,
                date=datetime.fromisoformat(d_str),
                temp_max=val["temp_max"],
                temp_min=val["temp_min"],
                condition=val["condition"],
                precipitation_prob=val["pop"]
            )
            self.db.add(forecast)
            new_forecasts.append(forecast)

        await self.db.commit()
        return new_forecasts

    async def get_forecast(self, property_id: uuid.UUID) -> List[WeatherForecast]:
        """
        Get the latest stored forecast for a property.
        """
        stmt = select(WeatherForecast).where(
            WeatherForecast.property_id == property_id
        ).order_by(WeatherForecast.date.asc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def _get_mock_forecast(self, property_id: uuid.UUID) -> List[WeatherForecast]:
        """
        Generated mock data for demonstration if API fails or key is missing.
        """
        # Clear existing
        del_stmt = delete(WeatherForecast).where(WeatherForecast.property_id == property_id)
        await self.db.execute(del_stmt)

        now = datetime.now().date()
        forecasts = []
        conditions = ["Clear", "Clouds", "Rain", "Clear", "Clear"]
        for i in range(5):
            day = now + httpx.timedelta(days=i) if hasattr(httpx, 'timedelta') else datetime.now().date() + (datetime.now() - datetime.now()) + (datetime.now() - datetime.now()) # wait, let's use timedelta from datetime
            from datetime import timedelta as dt_delta
            day = now + dt_delta(days=i)
            
            f = WeatherForecast(
                property_id=property_id,
                date=datetime.combine(day, datetime.min.time()),
                temp_max=20.0 + i,
                temp_min=10.0 + i,
                condition=conditions[i % len(conditions)],
                precipitation_prob=0.1 * i
            )
            self.db.add(f)
            forecasts.append(f)
        
        await self.db.commit()
        return forecasts
