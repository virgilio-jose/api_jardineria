from pydantic import BaseModel, Field
from typing import Optional

# Campos comunes que puede tener un servicio.
class ServicioBase(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    descripcion: Optional[str] = None
    precio_base: float = Field(ge=0)
    activo: Optional[bool] = True

class ServicioCreate(ServicioBase):
    pass

class ServicioUpdate(BaseModel):
    nombre: Optional[str] = None
    descripcion: Optional[str] = None
    precio_base: Optional[float] = Field(default=None, ge=0)
    activo: Optional[bool] = None

class ServicioResponse(ServicioBase):
    id: int

    class Config:
        from_attributes = True