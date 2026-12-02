import os
from decimal import Decimal, InvalidOperation
from typing import List

import requests
from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .database import Base, SessionLocal, engine, get_db
from .models import OrdenEmpleadoModel, OrdenModel, OrdenServicioModel
from .schemas import OrdenCreate, OrdenResponse, OrdenUpdate

# Al iniciar, SQLAlchemy crea las tablas necesarias si todavía no existen.
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Microservicio de Órdenes - Jardinería", version="1.0")

# Estas direcciones permiten que este microservicio consulte a los otros servicios.
CLIENTES_SERVICE_URL = os.getenv("CLIENTES_SERVICE_URL")
EMPLEADOS_SERVICE_URL = os.getenv("EMPLEADOS_SERVICE_URL")
SERVICIOS_SERVICE_URL = os.getenv("SERVICIOS_SERVICE_URL")

if not all([CLIENTES_SERVICE_URL, EMPLEADOS_SERVICE_URL, SERVICIOS_SERVICE_URL]):
    raise RuntimeError("Faltan variables de entorno de URLs de microservicios.")


# Antes de guardar una relación, comprobamos que el recurso realmente exista.
def _validar_recurso(url: str, nombre_recurso: str, recurso_id: int) -> dict:
    try:
        response = requests.get(f"{url}/{recurso_id}", timeout=5.0)
    except requests.RequestException:
        raise HTTPException(
            status_code=503,
            detail=f"No se pudo comunicar con el servicio de {nombre_recurso}",
        )

    if response.status_code == 404:
        raise HTTPException(
            status_code=400,
            detail=f"{nombre_recurso.capitalize()} con id {recurso_id} no existe",
        )
    if response.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail=f"Error al consultar {nombre_recurso} (código {response.status_code})",
        )
    return response.json()


# Consultamos el precio actual del servicio para calcular el total de la orden.
def _precio_servicio(servicio_id: int) -> float:
    service = _validar_recurso(
        f"{SERVICIOS_SERVICE_URL}/servicios",
        "servicio",
        servicio_id,
    )
    try:
        price = Decimal(str(service["precio_base"]))
    except (KeyError, InvalidOperation, ValueError):
        raise HTTPException(
            status_code=502,
            detail=f"El servicio {servicio_id} no tiene un precio valido",
        )
    if not price.is_finite() or price < 0:
        raise HTTPException(
            status_code=502,
            detail=f"El servicio {servicio_id} no tiene un precio valido",
        )
    return float(price.quantize(Decimal("0.01")))


# Sumamos con Decimal para evitar errores visibles al trabajar con decimales.
def _total_servicios(prices: list[float]) -> float:
    total = sum((Decimal(str(price)) for price in prices), Decimal("0"))
    return float(total.quantize(Decimal("0.01")))


# Las órdenes antiguas pueden tener un solo empleado o servicio; esta rutina
# copia esas referencias a las tablas nuevas sin borrar los datos existentes.
def _backfill_legacy_relations():
    db = SessionLocal()
    try:
        for order in db.query(OrdenModel).all():
            service_ids = {item.servicio_id for item in order.servicios_asociados}
            if order.servicio_id not in service_ids:
                order.servicios_asociados.append(
                    OrdenServicioModel(
                        servicio_id=order.servicio_id,
                        precio_unitario=order.total,
                    )
                )

            employee_ids = {item.empleado_id for item in order.empleados_asociados}
            if order.empleado_id is not None and order.empleado_id not in employee_ids:
                order.empleados_asociados.append(
                    OrdenEmpleadoModel(empleado_id=order.empleado_id)
                )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    finally:
        db.close()


_backfill_legacy_relations()


# Esta ruta confirma que el microservicio está disponible desde el gateway.
@app.get("/")
def read_root():
    return {"mensaje": "Microservicio de Órdenes funcionando correctamente"}


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "ordenes"}


# Al crear una orden primero verificamos sus relaciones y luego guardamos los datos.
@app.post("/ordenes", response_model=OrdenResponse, status_code=201)
def crear_orden(orden: OrdenCreate, db: Session = Depends(get_db)):
    _validar_recurso(
        f"{CLIENTES_SERVICE_URL}/clientes",
        "cliente",
        orden.cliente_id,
    )
    for empleado_id in orden.empleado_ids:
        _validar_recurso(
            f"{EMPLEADOS_SERVICE_URL}/empleados",
            "empleado",
            empleado_id,
        )
    # Reunimos el precio de cada servicio seleccionado para calcular el total.
    service_prices = {
        servicio_id: _precio_servicio(servicio_id)
        for servicio_id in orden.servicio_ids
    }

    # Conservamos los IDs principales por compatibilidad y además registramos todas las relaciones.
    new_order = OrdenModel(
        cliente_id=orden.cliente_id,
        empleado_id=orden.empleado_ids[0] if orden.empleado_ids else None,
        servicio_id=orden.servicio_ids[0],
        fecha_programada=orden.fecha_programada,
        estado=orden.estado,
        total=_total_servicios(list(service_prices.values())),
        notas=orden.notas,
    )
    new_order.empleados_asociados = [
        OrdenEmpleadoModel(empleado_id=empleado_id)
        for empleado_id in orden.empleado_ids
    ]
    new_order.servicios_asociados = [
        OrdenServicioModel(
            servicio_id=servicio_id,
            precio_unitario=service_prices[servicio_id],
        )
        for servicio_id in orden.servicio_ids
    ]
    db.add(new_order)
    db.commit()
    db.refresh(new_order)
    return new_order


# Devuelve todas las órdenes almacenadas, sin aplicar un filtro específico.
@app.get("/ordenes", response_model=List[OrdenResponse])
def listar_ordenes(db: Session = Depends(get_db)):
    return db.query(OrdenModel).all()


# Permite consultar el historial de trabajo asociado a un cliente.
@app.get("/ordenes/cliente/{cliente_id}", response_model=List[OrdenResponse])
def listar_historial_cliente(cliente_id: int, db: Session = Depends(get_db)):
    _validar_recurso(
        f"{CLIENTES_SERVICE_URL}/clientes",
        "cliente",
        cliente_id,
    )
    return (
        db.query(OrdenModel)
        .filter(OrdenModel.cliente_id == cliente_id)
        .order_by(OrdenModel.creada_en.desc())
        .all()
    )


# Busca una orden por su identificador y informa si no existe.
@app.get("/ordenes/{orden_id}", response_model=OrdenResponse)
def obtener_orden(orden_id: int, db: Session = Depends(get_db)):
    order = db.query(OrdenModel).filter(OrdenModel.id == orden_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Orden no encontrada")
    return order


# La actualización puede cambiar empleados, servicios o datos generales de la orden.
@app.put("/ordenes/{orden_id}", response_model=OrdenResponse)
def actualizar_orden(
    orden_id: int,
    datos: OrdenUpdate,
    db: Session = Depends(get_db),
):
    order = db.query(OrdenModel).filter(OrdenModel.id == orden_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Orden no encontrada")

    changes = datos.model_dump(exclude_unset=True)
    if "empleado_ids" in changes:
        employee_ids = changes.pop("empleado_ids") or []
        for employee_id in employee_ids:
            _validar_recurso(
                f"{EMPLEADOS_SERVICE_URL}/empleados",
                "empleado",
                employee_id,
            )
        # Se reutilizan las asignaciones existentes y solo se crean las que faltan.
        current_employees = {
            item.empleado_id: item
            for item in order.empleados_asociados
        }
        order.empleados_asociados = [
            current_employees.get(employee_id)
            or OrdenEmpleadoModel(empleado_id=employee_id)
            for employee_id in employee_ids
        ]
        order.empleado_id = employee_ids[0] if employee_ids else None

    if "servicio_ids" in changes:
        service_ids = changes.pop("servicio_ids")
        if not service_ids:
            raise HTTPException(
                status_code=422,
                detail="La orden debe tener al menos un servicio",
            )

        # Conservamos los precios históricos de los servicios que ya estaban asociados.
        old_prices = {
            item.servicio_id: item.precio_unitario
            for item in order.servicios_asociados
        }
        service_prices = {
            service_id: (
                old_prices[service_id]
                if service_id in old_prices and old_prices[service_id] is not None
                else _precio_servicio(service_id)
            )
            for service_id in service_ids
        }
        # Mantenemos las relaciones existentes y agregamos las nuevas seleccionadas.
        current_services = {
            item.servicio_id: item
            for item in order.servicios_asociados
        }
        new_service_associations = []
        for service_id in service_ids:
            association = current_services.get(service_id)
            if association is None:
                association = OrdenServicioModel(servicio_id=service_id)
            association.precio_unitario = service_prices[service_id]
            new_service_associations.append(association)
        order.servicios_asociados = new_service_associations
        order.servicio_id = service_ids[0]
        order.total = _total_servicios(list(service_prices.values()))

    # Los demás campos enviados se aplican directamente a la orden.
    for field, value in changes.items():
        setattr(order, field, value)

    db.commit()
    db.refresh(order)
    return order


# Elimina completamente una orden después de confirmar que existe.
@app.delete("/ordenes/{orden_id}")
def eliminar_orden(orden_id: int, db: Session = Depends(get_db)):
    order = db.query(OrdenModel).filter(OrdenModel.id == orden_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Orden no encontrada")

    db.delete(order)
    db.commit()
    return {"mensaje": f"Orden {orden_id} eliminada correctamente"}
