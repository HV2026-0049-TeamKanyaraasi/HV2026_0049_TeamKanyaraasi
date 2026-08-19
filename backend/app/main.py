import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

log = logging.getLogger("smartwater")
logging.basicConfig(level=logging.INFO)


def _check_db_connection() -> bool:
    try:
        from .database import Base, SessionLocal, engine

        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        log.info("[DB] Connected")
        return True
    except Exception as exc:
        log.exception("[DB] Connection failed: %s", exc)
        return False


def create_app(register_routes: bool = False) -> FastAPI:
    """Application factory."""
    if register_routes:
        from . import mqtt_ingest
        from .database import Base, engine
        from .routes import buildings as buildings_router
        from .routes import leaks as leaks_router
        from .routes import sensors as sensors_router
        from .routes import report as report_router

        @asynccontextmanager
        async def _lifespan(app: FastAPI):
            mqtt_host = os.environ.get("MQTT_HOST", "mqtt")
            mqtt_port = int(os.environ.get("MQTT_PORT", "1883"))
            mqtt_user = os.environ.get("MQTT_USERNAME")
            mqtt_pass = os.environ.get("MQTT_PASSWORD")

            try:
                Base.metadata.create_all(bind=engine)
                log.info("[DB] Schema ready")
            except Exception as exc:
                log.exception("[DB] Connection failed: %s", exc)

            app.state.db_connected = _check_db_connection()
            app.state.mqtt_connected = False
            app.state.mqtt_available = False

            listener = None
            try:
                listener = mqtt_ingest.LiveMQTTListener(
                    app=app,
                    broker=mqtt_host,
                    port=mqtt_port,
                    username=mqtt_user,
                    password=mqtt_pass,
                )
                app.state.mqtt_listener = listener
                listener.start()
            except Exception as exc:
                log.exception("[MQTT] Connection failed: %s", exc)
                app.state.mqtt_available = False
                app.state.mqtt_connected = False

            try:
                yield
            finally:
                try:
                    listener = getattr(app.state, "mqtt_listener", None)
                    if listener:
                        listener.stop()
                except Exception:
                    log.exception("[MQTT] Connection failed during shutdown")
                app.state.mqtt_connected = False
                app.state.mqtt_available = False

        app = FastAPI(title="SmartWater Guardian - Backend", lifespan=_lifespan)
        allowed_origins = [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        app.include_router(buildings_router.router)
        app.include_router(leaks_router.router)
        app.include_router(sensors_router.router)
        app.include_router(report_router.router)
    else:
        app = FastAPI(title="SmartWater Guardian - Backend")

    @app.get("/health")
    def health():
        db_ok = bool(getattr(app.state, "db_connected", False))
        if not db_ok:
            db_ok = _check_db_connection()
            app.state.db_connected = db_ok

        mqtt_ok = bool(getattr(app.state, "mqtt_connected", False))
        return {"status": "ok", "db": db_ok, "mqtt": mqtt_ok}

    return app


app: FastAPI = create_app(register_routes=False)
