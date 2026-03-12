from fastapi import FastAPI, HTTPException
from fastapi import FastAPI, HTTPException
from fastapi_pagination import add_pagination
from .schemas import UserCreate, UserRead, UserUpdate
from .users import auth_backend, fastapi_users, AUTH_URL_PATH
from fastapi.middleware.cors import CORSMiddleware
from .utils import simple_generate_unique_route_id
from app.routes.properties import router as properties_router
from app.api.routes.integrations import router as integrations_router
from app.api.routes.analytics import router as analytics_router
from app.api.routes.anomalies import router as anomalies_router
from app.api.routes.weather import router as weather_router
from app.api.routes.events import router as events_router
from app.api.routes.notifications import router as notifications_router
from app.api.routes.conversational import router as conversational_router
from app.api.routes.portfolio import router as portfolio_router
from app.config import settings
from app.core.error_handlers import problem_details_handler

app = FastAPI(
    generate_unique_id_function=simple_generate_unique_route_id,
    openapi_url=settings.OPENAPI_URL,
)
app.add_exception_handler(HTTPException, problem_details_handler)

# Middleware for CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include authentication and user management routes
app.include_router(
    fastapi_users.get_auth_router(auth_backend),
    prefix=f"/{AUTH_URL_PATH}/jwt",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
    prefix=f"/{AUTH_URL_PATH}",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_reset_password_router(),
    prefix=f"/{AUTH_URL_PATH}",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_verify_router(UserRead),
    prefix=f"/{AUTH_URL_PATH}",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
    prefix="/users",
    tags=["users"],
)

# Include integrations routes
app.include_router(integrations_router, prefix="/integrations", tags=["integrations"])

# Include analytics routes
app.include_router(analytics_router, prefix="/analytics", tags=["analytics"])

# Include anomalies routes
app.include_router(anomalies_router, prefix="/anomalies", tags=["anomalies"])

# Include weather routes
app.include_router(weather_router, prefix="/weather", tags=["weather"])

# Include events routes
app.include_router(events_router, prefix="/events", tags=["events"])

# Include notifications routes
app.include_router(notifications_router, prefix="/notifications", tags=["notifications"])
app.include_router(conversational_router, prefix="/conversational", tags=["Conversational AI"])
app.include_router(portfolio_router, prefix="/portfolio", tags=["Portfolio Benchmarking"])

# Include properties routes
app.include_router(properties_router, prefix="/properties")
add_pagination(app)
