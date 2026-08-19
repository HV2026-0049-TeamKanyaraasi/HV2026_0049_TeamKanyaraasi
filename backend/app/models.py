from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    ForeignKey,
    DateTime,
    UniqueConstraint,
    Index,
    Boolean,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .database import Base


class Building(Base):
    __tablename__ = "buildings"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    zones = relationship("Zone", back_populates="building")


class Zone(Base):
    __tablename__ = "zones"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    building_id = Column(Integer, ForeignKey("buildings.id"), nullable=False)
    building = relationship("Building", back_populates="zones")
    sensors = relationship("Sensor", back_populates="zone")


class Sensor(Base):
    __tablename__ = "sensors"
    id = Column(Integer, primary_key=True, index=True)
    sensor_id = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=True)
    building_id = Column(Integer, ForeignKey("buildings.id"), nullable=True)
    zone_id = Column(Integer, ForeignKey("zones.id"), nullable=True)
    zone = relationship("Zone", back_populates="sensors")


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    id = Column(Integer, primary_key=True, index=True)
    sensor_id = Column(Integer, ForeignKey("sensors.id"), nullable=False, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id"), nullable=False, index=True)
    zone_id = Column(Integer, ForeignKey("zones.id"), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)

    flow_rate = Column(Float, nullable=True)
    tank_level = Column(Float, nullable=True)
    pressure_bar = Column(Float, nullable=True)
    temperature_c = Column(Float, nullable=True)

    __table_args__ = (
        UniqueConstraint("sensor_id", "timestamp", name="u_sensor_timestamp"),
        Index("ix_sensor_time", "sensor_id", "timestamp"),
    )


class LeakIncident(Base):
        __tablename__ = "leak_incidents"
        id = Column(Integer, primary_key=True, index=True)
        sensor_id = Column(Integer, ForeignKey("sensors.id"), nullable=False, index=True)
        building_id = Column(Integer, ForeignKey("buildings.id"), nullable=False, index=True)
        zone_id = Column(Integer, ForeignKey("zones.id"), nullable=False, index=True)
        detected_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
        detection_type = Column(String, nullable=False)
        severity = Column(Integer, nullable=False, default=1)
        priority_score = Column(Float, nullable=False, default=0.0)
        estimated_loss_liters = Column(Float, nullable=True, default=0.0)
        status = Column(String, nullable=False, default='active')
        resolved_at = Column(DateTime(timezone=True), nullable=True)

        # AI-related fields
        ai_anomaly_score = Column(Float, nullable=True)
        # Default removed so incidents can represent "not analyzed" with NULL
        ai_detected = Column(Boolean, nullable=True)
        ai_model = Column(String, nullable=True)
        ai_reason = Column(String, nullable=True)
        detection_source = Column(String, nullable=False, default='RULE')

        # User report fields
        report_source = Column(String, nullable=True)  # e.g., 'user'
        photo_reference = Column(String, nullable=True)
        user_description = Column(String, nullable=True)
        cv_classification = Column(String, nullable=True)
        cv_confidence = Column(Float, nullable=True)

        __table_args__ = (
            Index("ix_leak_status", "status"),
        )
