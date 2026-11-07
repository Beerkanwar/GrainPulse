import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.db.session import SessionLocal
from app.db.init_db import init_database

from app.modules.auth.router import router as auth_router
from app.modules.masters.router import router as masters_router
from app.modules.procurement.router import router as procurement_router
from app.modules.quality.router import router as quality_router
from app.modules.inventory.router import router as inventory_router
from app.modules.production.router import router as production_router
from app.modules.utilities.router import router as utilities_router
from app.modules.costing.router import router as costing_router
from app.modules.analytics.router import router as analytics_router
from app.modules.imports.router import router as imports_router
from app.modules.audit.router import router as audit_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("grainpulse")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing GrainPulse application and database schema...")
    db = SessionLocal()
    try:
        init_database(db)
        logger.info("Database schema initialized and seed data verified successfully.")
    except Exception as e:
        logger.error(f"Error initializing database: {e}")
        if settings.APP_ENV in ("production", "prod"):
            raise
    finally:
        db.close()
    yield
    logger.info("GrainPulse application shutdown.")

app = FastAPI(
    title="GrainPulse API",
    description="Distillery Procurement, Production & Profitability Intelligence Application for Bokaro Spirits & Allied Industries Pvt. Ltd. (BSAIPL)",
    version="1.0.0",
    lifespan=lifespan
)

# CORS configuration: strict allowed origins with credentials (H-22)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)

# Health endpoints
@app.get("/health/live", tags=["Health"])
def health_live():
    return {"status": "alive", "service": "grainpulse-api"}

@app.get("/health/ready", tags=["Health"])
def health_ready():
    return {"status": "ready", "plant": "BOKARO", "version": "1.0.0"}

# API Routers
API_V1_PREFIX = "/api/v1"
app.include_router(auth_router, prefix=API_V1_PREFIX)
app.include_router(masters_router, prefix=API_V1_PREFIX)
app.include_router(procurement_router, prefix=API_V1_PREFIX)
app.include_router(quality_router, prefix=API_V1_PREFIX)
app.include_router(inventory_router, prefix=API_V1_PREFIX)
app.include_router(production_router, prefix=API_V1_PREFIX)
app.include_router(utilities_router, prefix=API_V1_PREFIX)
app.include_router(costing_router, prefix=API_V1_PREFIX)
app.include_router(analytics_router, prefix=API_V1_PREFIX)
app.include_router(imports_router, prefix=API_V1_PREFIX)
app.include_router(audit_router, prefix=API_V1_PREFIX)

# Static Frontend Production Serving (Unified Host)
import os
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

possible_dist_paths = [
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")),
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "dist")),
    os.path.abspath(os.path.join(os.path.dirname(__file__), "dist")),
    os.path.abspath(os.path.join(os.getcwd(), "frontend", "dist")),
    os.path.abspath(os.path.join(os.getcwd(), "dist")),
]
frontend_dist = next((p for p in possible_dist_paths if os.path.exists(p) and os.path.isdir(p)), None)

if frontend_dist:
    logger.info(f"Serving unified frontend distribution from: {frontend_dist}")
    assets_dir = os.path.join(frontend_dist, "assets")
    if os.path.exists(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        # Do not serve index.html for unmatched API, health, docs or static routes (H-23)
        normalized = full_path.lstrip("/").lower()
        if (
            normalized.startswith("api/")
            or normalized.startswith("health/")
            or normalized in ("api", "health", "openapi.json")
            or normalized.startswith("docs")
            or normalized.startswith("redoc")
        ):
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Endpoint not found")

        candidate = os.path.abspath(os.path.join(frontend_dist, full_path))
        # Prevent directory traversal attacks
        try:
            if os.path.commonpath([frontend_dist, candidate]) == frontend_dist:
                if os.path.exists(candidate) and os.path.isfile(candidate):
                    return FileResponse(candidate)
        except ValueError:
            pass

        return FileResponse(os.path.join(frontend_dist, "index.html"))


