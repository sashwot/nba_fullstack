from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from sqlalchemy.exc import OperationalError
from core.config import get_settings
from core.database import create_tables
from core.auth import get_current_user
from routers import auth, data_quality, predictions, watchparty
import models.watchparty
from schemas.user import UserResponse
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
log = logging.getLogger(__name__)

settings = get_settings()

# Rate limiter
limiter = Limiter(key_func=get_remote_address)

app = FastAPI(
    title       = "NBA Win Predictor API",
    description = "XGBoost-powered NBA game outcome prediction with user accounts",
    version     = "1.0.0",
)

# Rate limit error handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins     = [settings.FRONTEND_URL, "http://localhost:5173"],
    allow_credentials = True,
    allow_methods     = ["*"],
    allow_headers     = ["*"],
)

# Routers
app.include_router(auth.router)
app.include_router(data_quality.router)
app.include_router(predictions.router)
app.include_router(watchparty.router)

# Function: startup
@app.on_event("startup")
async def startup():
    log.info("Starting NBA Predictor API...")
    try:
        create_tables(retries=1 if settings.ENV == "development" else None)
        log.info("Database tables ready.")
    except OperationalError:
        if settings.ENV != "development":
            raise
        log.warning(
            "Database is unavailable; continuing in development mode. "
            "Database-backed endpoints may fail until MySQL is running."
        )

# Function: root
@app.get("/")
def root():
    return {"name": "NBA Win Predictor API", "version": "1.0.0", "status": "running"}

# Function: health
@app.get("/health")
def health():
    return {"status": "healthy"}

# Function: api_health
@app.get("/api/health")
def api_health():
    return {"status": "healthy"}

# Function: me
@app.get("/api/users/me", response_model=UserResponse)
def me(current_user=Depends(get_current_user)):
    return current_user
