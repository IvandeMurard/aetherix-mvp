from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi_pagination import Page, Params
from fastapi_pagination.ext.sqlalchemy import apaginate
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database import get_async_session
from app.db.models import Property, User
from app.schemas import PropertyRead, PropertyCreate
from app.users import current_active_user

router = APIRouter(tags=["property"])


def transform_properties(items):
    return [PropertyRead.model_validate(item) for item in items]


@router.get("/", response_model=Page[PropertyRead])
async def read_properties(
    db: AsyncSession = Depends(get_async_session),
    user: User = Depends(current_active_user),
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Page size"),
):
    params = Params(page=page, size=size)
    query = select(Property).filter(Property.tenant_id == user.tenant_id)
    return await apaginate(db, query, params, transformer=transform_properties)


@router.post("/", response_model=PropertyRead)
async def create_property(
    item: PropertyCreate,
    db: AsyncSession = Depends(get_async_session),
    user: User = Depends(current_active_user),
):
    # Enforce RLS logically at API level as well: ensuring the user's tenant ID matches the creation
    if item.tenant_id != user.tenant_id:
        raise HTTPException(status_code=403, detail="Cannot create property for a different tenant")

    db_item = Property(**item.model_dump())
    db.add(db_item)
    await db.commit()
    await db.refresh(db_item)
    return db_item


@router.delete("/{property_id}")
async def delete_property(
    property_id: UUID,
    db: AsyncSession = Depends(get_async_session),
    user: User = Depends(current_active_user),
):
    result = await db.execute(
        select(Property).filter(Property.id == property_id, Property.tenant_id == user.tenant_id)
    )
    item = result.scalars().first()

    if not item:
        raise HTTPException(status_code=404, detail="Property not found or not authorized")

    await db.delete(item)
    await db.commit()

    return {"message": "Property successfully deleted"}
