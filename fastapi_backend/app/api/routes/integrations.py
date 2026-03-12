import uuid
from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import User, Tenant, PMSIntegration
from app.database import get_async_session
from app.users import current_active_user
from app.schemas import PMSIntegrationCreate, PMSIntegrationRead
from app.services.pms_sync import ApaleoPMSService
from app.services.sync_manager import SyncManager

router = APIRouter()

@router.post("/pms/sync")
async def trigger_pms_sync(
    current_user: User = Depends(current_active_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Trigger a manual sync of properties and reservations for the tenant."""
    sync_manager = SyncManager(db)
    result = await sync_manager.perform_initial_sync(current_user.tenant_id)
    
    if result["status"] == "error":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result["message"]
        )
    
    return result

@router.post("/pms/webhook")
async def pms_webhook_receiver(
    payload: Dict[str, Any],
    db: AsyncSession = Depends(get_async_session)
):
    """
    Receive webhook events from Apaleo.
    In production, this would use a signature to verify the source.
    """
    event_type = payload.get("type")
    # For now, we assume the payload might contain a way to identify the tenant
    # or we use a fixed test tenant ID for simulation.
    # TODO: Implement proper tenant lookup from payload['accountCode'] or similar.
    
    # Simulation: find the first connected Apaleo integration
    stmt = select(PMSIntegration).where(PMSIntegration.pms_provider == "apaleo", PMSIntegration.is_connected == True)
    result = await db.execute(stmt)
    integration = result.scalar_one_or_none()
    
    if integration:
        sync_manager = SyncManager(db)
        await sync_manager.process_pms_event(integration.tenant_id, event_type, payload)
        return {"status": "processed"}
    
    return {"status": "ignored", "reason": "no active integration found"}

@router.post("/pms", response_model=PMSIntegrationRead)
async def connect_pms(
    pms_data: PMSIntegrationCreate,
    current_user: User = Depends(current_active_user),
    db: AsyncSession = Depends(get_async_session)
):
    """
    Connect a PMS provider to the current user's tenant.
    Validates credentials with the provider before saving.
    """
    tenant_id = current_user.tenant_id
    
    # Check if integration already exists
    existing_stmt = select(PMSIntegration).where(PMSIntegration.tenant_id == tenant_id)
    result = await db.execute(existing_stmt)
    existing = result.scalar_one_or_none()
    
    # Validate connection
    if pms_data.pms_provider == "apaleo":
        pms_service = ApaleoPMSService(
            client_id=pms_data.pms_client_id,
            client_secret=pms_data.pms_client_secret
        )
    else:
        # Fallback to mock or error
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported PMS provider: {pms_data.pms_provider}"
        )

    is_valid = await pms_service.validate_connection()
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Failed to validate PMS credentials with the provider."
        )

    if existing:
        existing.pms_provider = pms_data.pms_provider
        existing.pms_client_id = pms_data.pms_client_id
        existing.pms_client_secret = pms_data.pms_client_secret
        existing.is_connected = True
        pms_integration = existing
    else:
        pms_integration = PMSIntegration(
            tenant_id=tenant_id,
            pms_provider=pms_data.pms_provider,
            pms_client_id=pms_data.pms_client_id,
            pms_client_secret=pms_data.pms_client_secret,
            is_connected=True
        )
        db.add(pms_integration)
    
    await db.commit()
    await db.refresh(pms_integration)
    return pms_integration

@router.get("/pms", response_model=PMSIntegrationRead)
async def get_pms_connection(
    current_user: User = Depends(current_active_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get the current PMS integration for the tenant."""
    stmt = select(PMSIntegration).where(PMSIntegration.tenant_id == current_user.tenant_id)
    result = await db.execute(stmt)
    integration = result.scalar_one_or_none()
    
    if not integration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No PMS integration found for this tenant."
        )
    
    return integration
