from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _accept_legacy_single_ids(values):
    if not isinstance(values, dict):
        return values

    normalized = values.copy()
    if "servicio_ids" not in normalized and "servicio_id" in normalized:
        servicio_id = normalized["servicio_id"]
        normalized["servicio_ids"] = [] if servicio_id is None else [servicio_id]
    normalized.pop("servicio_id", None)

    if "empleado_ids" not in normalized and "empleado_id" in normalized:
        empleado_id = normalized["empleado_id"]
        normalized["empleado_ids"] = [] if empleado_id is None else [empleado_id]
    normalized.pop("empleado_id", None)
    return normalized


def _reject_duplicate_ids(values):
    if values is not None and len(values) != len(set(values)):
        raise ValueError("No se permiten referencias duplicadas")
    return values


ESTADOS_ORDEN = {
    "Pendiente",
    "Programada",
    "En proceso",
    "Completada",
    "Cancelada",
}


def validar_estado_orden(value: str | None) -> str | None:
    if value is None:
        return value
    value = value.strip()
    if value not in ESTADOS_ORDEN:
        estados = ", ".join(sorted(ESTADOS_ORDEN))
        raise ValueError(f"Estado invalido. Use uno de: {estados}")
    return value


class OrdenCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cliente_id: int
    empleado_ids: list[int] = Field(default_factory=list)
    servicio_ids: list[int] = Field(min_length=1)
    fecha_programada: datetime
    estado: str = "Pendiente"
    notas: str | None = None

    @field_validator("estado")
    @classmethod
    def validar_estado(cls, value):
        return validar_estado_orden(value)

    @model_validator(mode="before")
    @classmethod
    def aceptar_ids_individuales(cls, values):
        normalized = _accept_legacy_single_ids(values)
        if (
            isinstance(normalized, dict)
            and "servicio_ids" in normalized
            and normalized["servicio_ids"] is None
        ):
            raise ValueError("La orden debe tener al menos un servicio")
        return normalized

    @field_validator("empleado_ids", "servicio_ids")
    @classmethod
    def validar_ids_sin_repetir(cls, values):
        return _reject_duplicate_ids(values)


class OrdenUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    empleado_ids: list[int] | None = None
    servicio_ids: list[int] | None = None
    fecha_programada: datetime | None = None
    estado: str | None = None
    notas: str | None = None

    @field_validator("estado")
    @classmethod
    def validar_estado(cls, value):
        return validar_estado_orden(value)

    @model_validator(mode="before")
    @classmethod
    def aceptar_ids_individuales(cls, values):
        normalized = _accept_legacy_single_ids(values)
        if (
            isinstance(normalized, dict)
            and "servicio_ids" in normalized
            and normalized["servicio_ids"] is None
        ):
            raise ValueError("La orden debe tener al menos un servicio")
        return normalized

    @field_validator("servicio_ids")
    @classmethod
    def requiere_al_menos_un_servicio(cls, values):
        if values is not None and not values:
            raise ValueError("La orden debe tener al menos un servicio")
        return _reject_duplicate_ids(values)

    @field_validator("empleado_ids")
    @classmethod
    def validar_empleados_sin_repetir(cls, values):
        return _reject_duplicate_ids(values)


class OrdenServicioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    servicio_id: int
    precio_unitario: float | None


class OrdenResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    cliente_id: int
    empleado_id: int | None
    empleado_ids: list[int]
    servicio_id: int | None
    servicio_ids: list[int]
    servicios: list[OrdenServicioResponse]
    fecha_programada: datetime
    estado: str | None
    total: float | None
    notas: str | None
    creada_en: datetime
