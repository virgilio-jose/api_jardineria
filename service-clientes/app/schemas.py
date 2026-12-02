from pydantic import BaseModel, EmailStr, Field
from typing import Optional

# Campos comunes que puede tener un cliente.
class ClienteBase(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    telefono: Optional[str] = None
    direccion: Optional[str] = None
    email: Optional[str] = None
    activo: Optional[bool] = True

class ClienteCreate(ClienteBase):
    pass

class ClienteUpdate(BaseModel):
    nombre: Optional[str] = None
    telefono: Optional[str] = None
    direccion: Optional[str] = None
    email: Optional[str] = None
    activo: Optional[bool] = None


class ClientePerfilUpdate(BaseModel):
    nombre: Optional[str] = None
    telefono: Optional[str] = None
    direccion: Optional[str] = None


class ClienteResponse(ClienteBase):
    id: int

    class Config:
        from_attributes = True