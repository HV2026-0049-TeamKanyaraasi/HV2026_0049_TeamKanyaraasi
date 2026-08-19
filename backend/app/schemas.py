from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class SensorCreate(BaseModel):
    name: str
    location: Optional[str] = None

class SensorOut(BaseModel):
    id: int
    name: str
    location: Optional[str] = None

    class Config:
        orm_mode = True

class ReadingCreate(BaseModel):
    sensor_id: int
    timestamp: Optional[datetime] = None
    value: float

class ReadingOut(BaseModel):
    id: int
    sensor_id: int
    timestamp: datetime
    value: float

    class Config:
        orm_mode = True
