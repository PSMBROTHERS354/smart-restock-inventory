from contextlib import asynccontextmanager
import logging

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.config import settings
from app.database import SessionLocal, engine, init_db
from app.routers import alerts, products, query, restocks, simulation, suppliers, transactions
from app.services.simulation import run_simulation_tick

logger = logging.getLogger(__name__)
scheduler = BackgroundScheduler()


def _seed_if_empty() -> None:
    """Seed the database on startup if it's completely empty.

    Only fires when the products table has zero rows, so it never touches
    real data - it exists because Render's filesystem is ephemeral: a fresh
    deploy (or a restart on a plan without a persistent disk) starts from an
    empty database, and without this the app would boot with no products,
    no suppliers, nothing to demo.
    """
    from app.models.product import Product
    from app.seed import seed_database

    db = SessionLocal()
    try:
        if db.query(Product).count() > 0:
            return
        logger.info("Products table is empty - seeding database")
        stats = seed_database(db)
        logger.info(
            "Seeded %s suppliers, %s products, %s transactions",
            stats["suppliers"],
            stats["products"],
            stats["transactions"],
        )
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    _seed_if_empty()
    if settings.simulation_enabled:
        scheduler.add_job(
            run_simulation_tick,
            "interval",
            seconds=settings.simulation_interval_seconds,
            id="inventory_simulation",
            replace_existing=True,
        )
        scheduler.start()
        logger.info(
            "Simulation scheduler started (every %ss)", settings.simulation_interval_seconds
        )
    yield
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Simulation scheduler stopped")


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(products.router)
app.include_router(transactions.router)
app.include_router(alerts.router)
app.include_router(simulation.router)
app.include_router(query.router)
app.include_router(suppliers.router)
app.include_router(restocks.router)


@app.get("/health")
def health_check() -> dict:
    insp = inspect(engine)
    tables = insp.get_table_names()
    expected = {"suppliers", "products", "transactions", "alerts"}
    missing = expected - set(tables)
    row_counts = {}
    with engine.connect() as conn:
        for table in sorted(expected):
            if table in tables:
                row_counts[table] = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()

    return {
        "status": "ok" if not missing else "degraded",
        "tables": tables,
        "missing_tables": sorted(missing),
        "row_counts": row_counts,
        "simulation_enabled": settings.simulation_enabled,
    }
