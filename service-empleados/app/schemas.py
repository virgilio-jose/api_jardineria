from pydantic import BaseModel, Field
from typing import Optional

# Campos comunes que puede tener un empleado.
class EmpleadoBase(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    cargo: str = Field(min_length=1, max_length=100)
    telefono: Optional[str] = None
    estado: Optional[str] = "Disponible"

class EmpleadoCreate(EmpleadoBase):
    pass

class EmpleadoUpdate(BaseModel):
    nombre: Optional[str] = None
    cargo: Optional[str] = None
    telefono: Optional[str] = None
    estado: Optional[str] = None

class EmpleadoResponse(EmpleadoBase):
    id: int

    class Config:
        from_attributes = True