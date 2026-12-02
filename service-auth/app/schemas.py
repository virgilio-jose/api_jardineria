from pydantic import BaseModel, EmailStr, Field


class EmpleadoCuentaCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    empleado_id: int = Field(gt=0)


class CambioPassword(BaseModel):
    password: str = Field(min_length=8, max_length=72)


class UsuarioLogin(BaseModel):
    email: EmailStr
    password: str


class UsuarioResponse(BaseModel):
    id: int
    nombre: str
    email: str
    rol: str
    activo: bool
    empleado_id: int | None = None

    class Config:
        from_attributes = True


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioResponse
