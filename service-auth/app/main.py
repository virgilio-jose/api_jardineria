import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
import requests
from fastapi import Depends, FastAPI, Header, HTTPException, status
from sqlalchemy.orm import Session

from .database import Base, engine, get_db, SessionLocal
from .models import UsuarioModel
from .schemas import (
    CambioPassword,
    EmpleadoCuentaCreate,
    LoginResponse,
    UsuarioLogin,
    UsuarioResponse,
)

# Crea las tablas de autenticación si aún no existen.
Base.metadata.create_all(bind=engine)

# FastAPI publica las rutas para crear cuentas, iniciar sesión y consultar usuarios.
app = FastAPI(title="Microservicio de Autenticacion - Jardineria", version="1.0")

# Lee la configuración usada para firmar y validar los tokens de acceso.
JWT_SECRET = os.getenv("AUTH_SECRET_KEY")
if not JWT_SECRET:
    raise RuntimeError("La variable de entorno AUTH_SECRET_KEY no esta configurada.")

JWT_ALGORITHM = os.getenv("AUTH_JWT_ALGORITHM", "HS256")
JWT_EXPIRATION_MINUTES = int(os.getenv("AUTH_JWT_EXPIRATION_MINUTES", "60"))
EMPLEADOS_SERVICE_URL = os.getenv("EMPLEADOS_SERVICE_URL", "http://service-empleados:8000")


# Guarda la contraseña como un hash seguro antes de almacenarla.
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


# Comprueba si la contraseña ingresada corresponde al hash guardado.
def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


# Genera un token con la identidad, el rol y la fecha de expiración del usuario.
def crear_token(usuario: UsuarioModel) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(usuario.id),
        "email": usuario.email,
        "rol": usuario.rol,
        "empleado_id": usuario.empleado_id,
        "iat": now,
        "exp": now + timedelta(minutes=JWT_EXPIRATION_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


# Valida el token Bearer recibido y devuelve los datos incluidos en él.
def decode_token(authorization: str | None) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Se requiere un token Bearer",
        )

    token = authorization.split(" ", 1)[1].strip()
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="El token ha expirado")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token invalido")


# Busca al usuario autenticado y rechaza cuentas inexistentes o inactivas.
def usuario_actual(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> UsuarioModel:
    payload = decode_token(authorization)
    usuario = db.query(UsuarioModel).filter(UsuarioModel.id == int(payload["sub"])).first()
    if not usuario or not usuario.activo:
        raise HTTPException(status_code=401, detail="Usuario no autorizado")
    return usuario


# Restringe la ruta a usuarios con rol de administrador.
def require_admin(usuario: UsuarioModel = Depends(usuario_actual)) -> UsuarioModel:
    if usuario.rol != "administrador":
        raise HTTPException(status_code=403, detail="Se requiere el rol administrador")
    return usuario


# Crea el administrador inicial cuando sus credenciales están configuradas.
def seed_admin(db: Session) -> None:
    email = os.getenv("ADMIN_EMAIL")
    password = os.getenv("ADMIN_PASSWORD")
    if not email or not password:
        return

    usuario = db.query(UsuarioModel).filter(UsuarioModel.email == email).first()
    if usuario:
        if usuario.rol != "administrador":
            usuario.rol = "administrador"
            db.commit()
        return

    db.add(
        UsuarioModel(
            nombre="Administrador",
            email=email,
            password_hash=hash_password(password),
            rol="administrador",
            activo=True,
        )
    )
    db.commit()


# Agrega la columna de vínculo con empleado a las bases de datos existentes.
def migrate_link_columns() -> None:
    from sqlalchemy import text

    with engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS empleado_id INTEGER")
        )


# Prepara la base de datos y la cuenta inicial al iniciar el microservicio.
@app.on_event("startup")
def iniciar_servicio():
    migrate_link_columns()
    db = SessionLocal()
    try:
        seed_admin(db)
    finally:
        db.close()


# Confirma que el microservicio de autenticación está disponible.
@app.get("/")
def read_root():
    return {"mensaje": "Microservicio de Autenticacion funcionando correctamente"}


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "auth"}


# Antes de crear la cuenta confirmamos que el empleado exista y que no tenga otra cuenta.
@app.post("/auth/users/employee", response_model=UsuarioResponse, status_code=201)
def crear_cuenta_empleado(
    datos: EmpleadoCuentaCreate,
    db: Session = Depends(get_db),
    _: UsuarioModel = Depends(require_admin),
):
    email = str(datos.email).strip().lower()

    # Evita repetir el correo o vincular más de una cuenta al mismo empleado.
    existente = db.query(UsuarioModel).filter(UsuarioModel.email == email).first()
    if existente:
        raise HTTPException(status_code=409, detail="El email ya esta registrado")

    vinculo_existente = (
        db.query(UsuarioModel)
        .filter(
            UsuarioModel.rol == "empleado",
            UsuarioModel.empleado_id == datos.empleado_id,
        )
        .first()
    )
    if vinculo_existente:
        raise HTTPException(status_code=409, detail="El empleado ya tiene una cuenta")

    # Se consulta al microservicio de empleados para confirmar el vínculo.
    try:
        response = requests.get(
            f"{EMPLEADOS_SERVICE_URL}/empleados/{datos.empleado_id}",
            timeout=5,
        )
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=503,
            detail=f"No se pudo consultar el servicio de empleados: {exc}",
        )

    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="Error consultando empleados")

    # Se guarda la cuenta asociada al empleado y nunca se almacena la contraseña original.
    empleado = response.json()
    usuario = UsuarioModel(
        nombre=empleado["nombre"],
        email=email,
        password_hash=hash_password(datos.password),
        rol="empleado",
        activo=True,
        empleado_id=datos.empleado_id,
    )
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


# Este bloque verifica las credenciales y entrega un token con la identidad del usuario.
@app.post("/auth/login", response_model=LoginResponse)
def iniciar_sesion(datos: UsuarioLogin, db: Session = Depends(get_db)):
    email = str(datos.email).strip().lower()
    usuario = db.query(UsuarioModel).filter(UsuarioModel.email == email).first()
    if not usuario or not usuario.activo:
        raise HTTPException(status_code=401, detail="Credenciales invalidas")
    if not verify_password(datos.password, usuario.password_hash):
        raise HTTPException(status_code=401, detail="Credenciales invalidas")

    # Se revisan los roles permitidos y se exige el vínculo cuando corresponde a un empleado.
    if usuario.rol not in {"administrador", "empleado"}:
        raise HTTPException(
            status_code=403,
            detail="Solo el administrador y los empleados pueden iniciar sesion",
        )
    if usuario.rol == "empleado" and usuario.empleado_id is None:
        raise HTTPException(
            status_code=403,
            detail="La cuenta de empleado no tiene un empleado vinculado",
        )

    return LoginResponse(access_token=crear_token(usuario), usuario=usuario)


# La información devuelta corresponde a la cuenta identificada por el token.
@app.get("/auth/me", response_model=UsuarioResponse)
def obtener_usuario_actual(usuario: UsuarioModel = Depends(usuario_actual)):
    return usuario


# Solo el administrador puede consultar todas las cuentas de empleados.
@app.get("/auth/users", response_model=list[UsuarioResponse])
def listar_usuarios(
    db: Session = Depends(get_db),
    _: UsuarioModel = Depends(require_admin),
):
    return (
        db.query(UsuarioModel)
        .filter(UsuarioModel.rol == "empleado")
        .order_by(UsuarioModel.id)
        .all()
    )


# Desde aquí el administrador puede asignar una nueva contraseña a una cuenta existente.
@app.patch("/auth/users/{usuario_id}/password", response_model=UsuarioResponse)
def cambiar_password(
    usuario_id: int,
    datos: CambioPassword,
    db: Session = Depends(get_db),
    _: UsuarioModel = Depends(require_admin),
):
    usuario = db.query(UsuarioModel).filter(UsuarioModel.id == usuario_id).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    # Esta operación está limitada a cuentas con rol de empleado.
    if usuario.rol != "empleado":
        raise HTTPException(
            status_code=400,
            detail="El administrador solo puede cambiar contrasenas de empleados",
        )

    usuario.password_hash = hash_password(datos.password)
    db.commit()
    db.refresh(usuario)
    return usuario
