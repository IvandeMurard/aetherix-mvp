import httpx
from datetime import datetime
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from pydantic import BaseModel

class PMSConnectionError(Exception):
    """Raised when PMS connection fails."""
    pass

class BasePMSService(ABC):
    @abstractmethod
    async def validate_connection(self) -> bool:
        pass

    @abstractmethod
    async def fetch_properties(self) -> list:
        pass

class ApaleoPMSService(BasePMSService):
    def __init__(self, client_id: str, client_secret: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self.auth_url = "https://identity.apaleo.com/connect/token"
        self.api_base_url = "https://api.apaleo.com"
        self.access_token: Optional[str] = None

    async def _get_access_token(self) -> str:
        """Fetch a new access token using client credentials flow."""
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    self.auth_url,
                    data={
                        "grant_type": "client_credentials",
                        "client_id": self.client_id,
                        "client_secret": self.client_secret,
                        "scope": "reservations.read inventory.read profiles.read"
                    },
                    headers={"Content-Type": "application/x-www-form-urlencoded"}
                )
                response.raise_for_status()
                data = response.json()
                self.access_token = data["access_token"]
                if not self.access_token:
                    raise PMSConnectionError("No access token in response")
                return self.access_token
            except httpx.HTTPStatusError as e:
                raise PMSConnectionError(f"Apaleo Auth Error: {e.response.text}")
            except Exception as e:
                raise PMSConnectionError(f"Apaleo Connection Failed: {str(e)}")

    async def validate_connection(self) -> bool:
        """Validate the connection by attempting to fetch the token and a simple API call."""
        try:
            token = await self._get_access_token()
            # Try fetching properties as a validation step
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.api_base_url}/inventory/v1/properties",
                    headers={"Authorization": f"Bearer {token}"}
                )
                response.raise_for_status()
                return True
        except Exception:
            return False

    async def fetch_properties(self) -> list[Dict[str, Any]]:
        """Fetch list of properties from Apaleo."""
        if not self.access_token:
            await self._get_access_token()
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_base_url}/inventory/v1/properties",
                headers={"Authorization": f"Bearer {self.access_token}"}
            )
            response.raise_for_status()
            properties = response.json().get("properties", [])
            return properties

    async def fetch_reservations(self, property_id: str, from_date: datetime, to_date: datetime) -> list[Dict[str, Any]]:
        """Fetch reservations for a specific property within a date range."""
        if not self.access_token:
            await self._get_access_token()
        
        async with httpx.AsyncClient() as client:
            params = {
                "propertyId": property_id,
                "from": from_date.isoformat(),
                "to": to_date.isoformat(),
                "expand": "timeSlices", # Get guest counts etc.
                "pageSize": 100
            }
            response = await client.get(
                f"{self.api_base_url}/booking/v1/reservations",
                params=params,
                headers={"Authorization": f"Bearer {self.access_token}"}
            )
            response.raise_for_status()
            reservations = response.json().get("reservations", [])
            return reservations

    async def get_reservation(self, reservation_id: str) -> Dict[str, Any]:
        """Fetch full details for a specific reservation."""
        if not self.access_token:
            await self._get_access_token()
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_base_url}/booking/v1/reservations/{reservation_id}",
                params={"expand": "timeSlices"},
                headers={"Authorization": f"Bearer {self.access_token}"}
            )
            response.raise_for_status()
            return response.json()
