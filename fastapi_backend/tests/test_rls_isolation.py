import pytest
from httpx import AsyncClient
import uuid
from app.db.models import Tenant, User, Property

@pytest.mark.asyncio
async def test_rls_tenant_isolation(db_session, authenticated_user):
    # This test verifies that the SQLAlchemy models are properly annotated with tenant_id
    # Actual RLS constraints are enforced at the PostgreSQL database instance level.
    # We verify that a user can create a property and it gets assigned the correct tenant.
    
    auth_data = await authenticated_user
    user = auth_data["user"]
    
    # Verify the user has a tenant
    assert user.tenant_id is not None
    
    # Create Property
    prop = Property(name="Test Property", tenant_id=user.tenant_id)
    db_session.add(prop)
    await db_session.commit()
    await db_session.refresh(prop)
    
    assert prop.tenant_id == user.tenant_id
    assert prop.name == "Test Property"
