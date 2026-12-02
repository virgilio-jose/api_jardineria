from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from .database import Base


class OrdenModel(Base):
    __tablename__ = "ordenes"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    cliente_id = Column(Integer, nullable=False, index=True)
    empleado_id = Column(Integer, nullable=True, index=True)
    servicio_id = Column(Integer, nullable=False, index=True)
    fecha_programada = Column(DateTime, nullable=False)
    estado = Column(String(40), default="Pendiente")
    total = Column(Float, nullable=True)
    notas = Column(String(300), nullable=True)
    creada_en = Column(DateTime, default=datetime.utcnow)

    empleados_asociados = relationship(
        "OrdenEmpleadoModel",
        back_populates="orden",
        cascade="all, delete-orphan",
    )
    servicios_asociados = relationship(
        "OrdenServicioModel",
        back_populates="orden",
        cascade="all, delete-orphan",
    )

    @property
    def empleado_ids(self):
        return [asignacion.empleado_id for asignacion in self.empleados_asociados]

    @property
    def servicio_ids(self):
        return [servicio.servicio_id for servicio in self.servicios_asociados]

    @property
    def servicios(self):
        return self.servicios_asociados


class OrdenEmpleadoModel(Base):
    __tablename__ = "orden_empleados"

    orden_id = Column(
        Integer,
        ForeignKey("ordenes.id", ondelete="CASCADE"),
        primary_key=True,
    )
    empleado_id = Column(Integer, primary_key=True)

    orden = relationship("OrdenModel", back_populates="empleados_asociados")


class OrdenServicioModel(Base):
    __tablename__ = "orden_servicios"

    orden_id = Column(
        Integer,
        ForeignKey("ordenes.id", ondelete="CASCADE"),
        primary_key=True,
    )
    servicio_id = Column(Integer, primary_key=True)
    precio_unitario = Column(Float, nullable=True)

    orden = relationship("OrdenModel", back_populates="servicios_asociados")
