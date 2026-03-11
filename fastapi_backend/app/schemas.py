import uuid
from typing import Optional
from datetime import datetime

from fastapi_users import schemas
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

class BaseModelCamel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

class TenantRead(BaseModelCamel):
    id: uuid.UUID
    name: str
    created_at: datetime

class UserRead(schemas.BaseUser[uuid.UUID]):
    tenant_id: uuid.UUID
    role: str
    created_at: datetime

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

class UserCreate(schemas.BaseUserCreate):
    tenant_id: uuid.UUID
    role: str = "user"

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

class UserUpdate(schemas.BaseUserUpdate):
    role: Optional[str] = None

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

class PropertyBase(BaseModelCamel):
    name: str
    gps_lat: Optional[float] = None
    gps_lng: Optional[float] = None

class PropertyCreate(PropertyBase):
    tenant_id: uuid.UUID

class PropertyRead(PropertyBase):
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_at: datetime
