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
    tenant_id: Optional[uuid.UUID] = None
    company_name: Optional[str] = None
    role: str = "user"

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

class UserUpdate(schemas.BaseUserUpdate):
    role: Optional[str] = None

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

class PropertyBase(BaseModelCamel):
    name: str
    external_id: Optional[str] = None
    gps_lat: Optional[float] = None
    gps_lng: Optional[float] = None

class PropertyCreate(PropertyBase):
    tenant_id: uuid.UUID

class PropertyRead(PropertyBase):
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_at: datetime

class ReservationBase(BaseModelCamel):
    external_id: str
    status: str
    arrival_date: datetime
    departure_date: datetime
    adults: int = 1
    children: int = 0

class ReservationCreate(ReservationBase):
    tenant_id: uuid.UUID
    property_id: uuid.UUID

class ReservationRead(ReservationBase):
    id: uuid.UUID
    tenant_id: uuid.UUID
    property_id: uuid.UUID
    created_at: datetime

class PMSIntegrationBase(BaseModelCamel):
    pms_provider: str
    pms_client_id: str
    is_connected: bool = False

class PMSIntegrationCreate(PMSIntegrationBase):
    pms_client_secret: str

class PMSIntegrationUpdate(BaseModelCamel):
    pms_provider: Optional[str] = None
    pms_client_id: Optional[str] = None
    pms_client_secret: Optional[str] = None
    is_connected: Optional[bool] = None

class PMSIntegrationRead(PMSIntegrationBase):
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_at: datetime
    created_at: datetime
    updated_at: datetime

class AnomalyBase(BaseModelCamel):
    type: str # Spike, Dip
    date: datetime
    baseline_value: float
    actual_value: float
    severity: str # Low, Medium, High
    status: str = "Active" # Active, Acknowledged, Dismissed
    recommendation: Optional[str] = None

class AnomalyUpdate(BaseModelCamel):
    status: Optional[str] = None
    feedback: Optional[str] = None

class AnomalyRead(AnomalyBase):
    id: uuid.UUID
    tenant_id: uuid.UUID
    property_id: uuid.UUID
    feedback: Optional[str] = None
    estimated_roi_impact: float = 0.0
    acknowledged_by_id: Optional[uuid.UUID] = None
    created_at: datetime
    updated_at: datetime

class WeatherForecastBase(BaseModelCamel):
    date: datetime
    temp_max: float
    temp_min: float
    condition: str
    precipitation_prob: float

class WeatherForecastRead(WeatherForecastBase):
    id: uuid.UUID
    property_id: uuid.UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class LocalEventBase(BaseModelCamel):
    external_id: str
    title: str
    category: str
    start_time: datetime
    end_time: datetime
    rank: int
    attendance: int

class LocalEventRead(LocalEventBase):
    id: uuid.UUID
    property_id: uuid.UUID
    created_at: datetime

class PropertyBenchmark(BaseModelCamel):
    property_id: uuid.UUID
    property_name: str
    occupancy_rate: float
    estimated_revenue: float
    revenue_variance: float # % variance from portfolio avg

class PortfolioSummary(BaseModelCamel):
    total_properties: int
    total_revenue: float
    avg_occupancy: float
    total_roi_impact: float
    property_benchmarks: list[PropertyBenchmark]

class ROITrendPoint(BaseModelCamel):
    week_start: datetime
    total_roi: float

class ROITrend(BaseModelCamel):
    points: list[ROITrendPoint]
