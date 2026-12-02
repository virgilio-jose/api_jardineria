from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from typing import List
from .database import engine, Base, get_db
from .models import ClienteModel
from .schemas import ClienteCreate, ClientePerfilUpdate, ClienteUpdate, ClienteResponse

# Al iniciar el servicio, SQLAlchemy crea las tablas de clientes si aún no existen.
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Microservicio de Clientes - Jardinería", version="1.0")

# Respuesta simple para saber si el servicio funciona.
@app.get("/")
def read_root():
    return {"mensaje": "Microservicio de Clientes funcionando correctamente"}


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "clientes"}

# Antes de registrar el cliente, verificamos que su correo no esté repetido.
@app.post("/clientes", response_model=ClienteResponse, status_code=201)
def crear_cliente(cliente: ClienteCreate, db: Session = Depends(get_db)):
    # Un cliente puede no tener correo, pero si lo tiene debe ser único.
    if cliente.email:
        existente = (
            db.query(ClienteModel)
            .filter(func.lower(ClienteModel.email) == cliente.email.strip().lower())
            .first()
        )
        if existente:
            raise HTTPException(status_code=409, detail="El email ya esta registrado")
    nuevo_cliente = ClienteModel(**cliente.model_dump())
    db.add(nuevo_cliente)
    db.commit()
    db.refresh(nuevo_cliente)
    return nuevo_cliente

# Permite obtener todos los clientes y también filtrar por correo.
@app.get("/clientes", response_model=List[ClienteResponse])
def listar_clientes(email: str | None = None, db: Session = Depends(get_db)):
    consulta = db.query(ClienteModel)
    if email:
        consulta = consulta.filter(func.lower(ClienteModel.email) == email.strip().lower())
    return consulta.all()

# Busca un cliente por su identificador y devuelve un error si no existe.
@app.get("/clientes/{cliente_id}", response_model=ClienteResponse)
def obtener_cliente(cliente_id: int, db: Session = Depends(get_db)):
    cliente = db.query(ClienteModel).filter(ClienteModel.id == cliente_id).first()
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return cliente


# Esta ruta ofrece una vista sencilla de los datos personales del cliente.
@app.get("/clientes/{cliente_id}/perfil", response_model=ClienteResponse)
def obtener_perfil_cliente(cliente_id: int, db: Session = Depends(get_db)):
    cliente = db.query(ClienteModel).filter(ClienteModel.id == cliente_id).first()
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return cliente


# Actualiza únicamente los datos que forman el perfil básico del cliente.
@app.put("/clientes/{cliente_id}/perfil", response_model=ClienteResponse)
def actualizar_perfil_cliente(
    cliente_id: int,
    datos: ClientePerfilUpdate,
    db: Session = Depends(get_db),
):
    cliente = db.query(ClienteModel).filter(ClienteModel.id == cliente_id).first()
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(cliente, campo, valor)

    db.commit()
    db.refresh(cliente)
    return cliente

# Actualiza el registro completo permitido, pero conserva los campos no enviados.
@app.put("/clientes/{cliente_id}", response_model=ClienteResponse)
def actualizar_cliente(cliente_id: int, datos: ClienteUpdate, db: Session = Depends(get_db)):
    cliente = db.query(ClienteModel).filter(ClienteModel.id == cliente_id).first()
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    changes = datos.model_dump(exclude_unset=True)
    email = changes.get("email")
    if email:
        existente = (
            db.query(ClienteModel)
            .filter(
                func.lower(ClienteModel.email) == email.strip().lower(),
                ClienteModel.id != cliente_id,
            )
            .first()
        )
        if existente:
            raise HTTPException(status_code=409, detail="El email ya esta registrado")

    # Solo se modifican los campos incluidos en la petición.
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(cliente, campo, valor)

    db.commit()
    db.refresh(cliente)
    return cliente

# Elimina el cliente elegido.
@app.delete("/clientes/{cliente_id}")
def eliminar_cliente(cliente_id: int, db: Session = Depends(get_db)):
    cliente = db.query(ClienteModel).filter(ClienteModel.id == cliente_id).first()
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    db.delete(cliente)
    db.commit()
    return {"mensaje": f"Cliente {cliente_id} eliminado correctamente"}