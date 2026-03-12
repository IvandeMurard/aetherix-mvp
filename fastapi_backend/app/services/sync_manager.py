import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import Tenant, Property, Reservation, PMSIntegration
from app.services.pms_sync import ApaleoPMSService
from app.schemas import PropertyCreate, ReservationCreate

class SyncManager:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def perform_initial_sync(self, tenant_id: uuid.UUID):
        """
        Orchestrate the initial historical sync for a tenant.
        1. Fetch properties
        2. For each property, fetch last 90 days of reservations
        """
        # Get PMS integration
        stmt = select(PMSIntegration).where(PMSIntegration.tenant_id == tenant_id)
        result = await self.db.execute(stmt)
        integration = result.scalar_one_or_none()
        
        if not integration or not integration.is_connected:
            return {"status": "error", "message": "PMS not connected"}

        if integration.pms_provider == "apaleo":
            pms_service = ApaleoPMSService(
                client_id=integration.pms_client_id,
                client_secret=integration.pms_client_secret
            )
        else:
            return {"status": "error", "message": "Unsupported PMS provider"}

        # 1. Sync Properties
        pms_properties = await pms_service.fetch_properties()
        local_properties = []
        for p in pms_properties:
            # Check if property already exists
            prop_stmt = select(Property).where(
                Property.tenant_id == tenant_id, 
                Property.external_id == p["id"]
            )
            prop_result = await self.db.execute(prop_stmt)
            existing_prop = prop_result.scalar_one_or_none()
            
            if not existing_prop:
                new_prop = Property(
                    tenant_id=tenant_id,
                    name=p["name"],
                    external_id=p["id"],
                    # Apaleo usually provides city/location but lat/lng might need extra calls
                )
                self.db.add(new_prop)
                local_properties.append(new_prop)
            else:
                local_properties.append(existing_prop)
        
        await self.db.commit()
        for lp in local_properties:
            await self.db.refresh(lp)

        # 2. Sync Reservations (Last 90 days + Next 30 days)
        from_date = datetime.now() - timedelta(days=90)
        to_date = datetime.now() + timedelta(days=30)
        
        total_synced = 0
        for lp in local_properties:
            if not lp.external_id:
                continue
                
            pms_reservations = await pms_service.fetch_reservations(
                property_id=lp.external_id,
                from_date=from_date,
                to_date=to_date
            )
            
            for res in pms_reservations:
                # Upsert reservation based on external_id
                res_stmt = select(Reservation).where(
                    Reservation.property_id == lp.id,
                    Reservation.external_id == res["id"]
                )
                res_result = await self.db.execute(res_stmt)
                existing_res = res_result.scalar_one_or_none()
                
                # Extract arrival/departure
                arrival = datetime.fromisoformat(res["arrival"].replace("Z", "+00:00"))
                departure = datetime.fromisoformat(res["departure"].replace("Z", "+00:00"))
                
                # Guest counts (simple logic for now)
                adults = 0
                children = 0
                for ts in res.get("timeSlices", []):
                    # Take max from any time slice as a proxy
                    adults = max(adults, ts.get("adults", 0))
                    children = max(children, ts.get("children", 0))

                if existing_res:
                    existing_res.status = res["status"]
                    existing_res.arrival_date = arrival
                    existing_res.departure_date = departure
                    existing_res.adults = adults
                    existing_res.children = children
                else:
                    new_res = Reservation(
                        tenant_id=tenant_id,
                        property_id=lp.id,
                        external_id=res["id"],
                        status=res["status"],
                        arrival_date=arrival,
                        departure_date=departure,
                        adults=adults,
                        children=children
                    )
                    self.db.add(new_res)
                    total_synced += 1
        
        await self.db.commit()
        return {"status": "success", "properties_synced": len(local_properties), "reservations_synced": total_synced}

    async def _upsert_reservation(self, tenant_id: uuid.UUID, property_external_id: str, res_data: Dict[str, Any]):
        """Helper to upsert a reservation from PMS data."""
        # Find property
        prop_stmt = select(Property).where(Property.tenant_id == tenant_id, Property.external_id == property_external_id)
        prop_result = await self.db.execute(prop_stmt)
        prop = prop_result.scalar_one_or_none()
        if not prop:
            return

        res_stmt = select(Reservation).where(Reservation.property_id == prop.id, Reservation.external_id == res_data["id"])
        res_result = await self.db.execute(res_stmt)
        existing_res = res_result.scalar_one_or_none()

        arrival = datetime.fromisoformat(res_data["arrival"].replace("Z", "+00:00"))
        departure = datetime.fromisoformat(res_data["departure"].replace("Z", "+00:00"))
        
        adults = 0
        children = 0
        for ts in res_data.get("timeSlices", []):
            adults = max(adults, ts.get("adults", 0))
            children = max(children, ts.get("children", 0))

        if existing_res:
            existing_res.status = res_data["status"]
            existing_res.arrival_date = arrival
            existing_res.departure_date = departure
            existing_res.adults = adults
            existing_res.children = children
        else:
            new_res = Reservation(
                tenant_id=tenant_id,
                property_id=prop.id,
                external_id=res_data["id"],
                status=res_data["status"],
                arrival_date=arrival,
                departure_date=departure,
                adults=adults,
                children=children
            )
            self.db.add(new_res)

    async def process_pms_event(self, tenant_id: uuid.UUID, event_type: str, payload: Dict[str, Any]):
        """Handle an incoming PMS webhook event."""
        # Get integration to get service
        stmt = select(PMSIntegration).where(PMSIntegration.tenant_id == tenant_id)
        result = await self.db.execute(stmt)
        integration = result.scalar_one_or_none()
        
        if not integration or not integration.is_connected:
            return

        pms_service = ApaleoPMSService(integration.pms_client_id, integration.pms_client_secret)

        if event_type in ["ReservationCreated", "ReservationUpdated", "ReservationCanceled"]:
            res_id = payload.get("id")
            if not res_id: return
            
            # For created/updated, we usually want full details
            # If payload is minimal, fetch full record
            res_full = await pms_service.get_reservation(res_id)
            property_id = res_full.get("property", {}).get("id")
            if property_id:
                await self._upsert_reservation(tenant_id, property_id, res_full)
                await self.db.commit()
