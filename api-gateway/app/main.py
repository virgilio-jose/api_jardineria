from pathlib import Path
import os
import json
import requests
import jwt
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

# Crea la aplicación principal del API Gateway.
app = FastAPI(title="API Gateway - Sistema Jardinería")

# Configura qué páginas pueden usar la API desde el navegador.
raw_origins = os.getenv("CORS_ORIGINS", "*")
allow_origins = (
    ["*"]
    if raw_origins.strip() == "*"
    else [o.strip() for o in raw_origins.split(",") if o.strip()]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)

JWT_SECRET = os.getenv("AUTH_SECRET_KEY")
JWT_ALGORITHM = os.getenv("AUTH_JWT_ALGORITHM", "HS256")

# Solo esta ruta pública permite iniciar sesión sin enviar un token previo.
PUBLIC_POST_PATHS = {"/api/auth/auth/login"}


# La firma, la expiración y el formato del JWT se verifican antes de continuar.
def decode_bearer_token(request: Request) -> dict:
    authorization = request.headers.get("Authorization")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Se requiere autenticacion")
    if not JWT_SECRET:
        raise HTTPException(status_code=500, detail="El Gateway no tiene configurada la clave JWT")

    token = authorization.split(" ", 1)[1].strip()
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="El token ha expirado")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token invalido")

# Guarda las direcciones de cada microservicio.
SERVICES = {
    "clientes": os.getenv("CLIENTES_SERVICE_URL", "http://service-clientes:8000"),
    "empleados": os.getenv("EMPLEADOS_SERVICE_URL", "http://service-empleados:8000"),
    "servicios": os.getenv("SERVICIOS_SERVICE_URL", "http://service-servicios:8000"),
    "ordenes": os.getenv("ORDENES_SERVICE_URL", "http://service-ordenes:8000"),
    "auth": os.getenv("AUTH_SERVICE_URL", "http://service-auth:8000"),
}

# Sirve los archivos del frontend desde la misma aplicación.
FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"
app.mount("/frontend", StaticFiles(directory=FRONTEND_DIR), name="frontend")


@app.middleware("http")
async def disable_frontend_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/frontend/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def add_order_display_names(orders):
    order_list = orders if isinstance(orders, list) else [orders]
    if not order_list:
        return orders

    names = {}
    for service in ("clientes", "empleados", "servicios"):
        try:
            collection_response = requests.get(
                f"{SERVICES[service]}/{service}",
                timeout=5,
            )
        except requests.RequestException as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Error consultando el servicio de {service}: {exc}",
            )
        if collection_response.status_code != 200:
            raise HTTPException(
                status_code=502,
                detail=f"No se pudieron cargar los nombres de {service}",
            )
        try:
            collection = collection_response.json()
        except requests.exceptions.JSONDecodeError:
            raise HTTPException(
                status_code=502,
                detail=f"Respuesta invalida del servicio de {service}",
            )
        if not isinstance(collection, list):
            raise HTTPException(
                status_code=502,
                detail=f"Respuesta invalida del servicio de {service}",
            )
        names[service] = {
            entry["id"]: entry["nombre"]
            for entry in collection
            if isinstance(entry, dict) and "id" in entry and "nombre" in entry
        }

    for order in order_list:
        if not isinstance(order, dict):
            raise HTTPException(status_code=502, detail="Respuesta invalida de ordenes")
        employee_ids = order.get("empleado_ids")
        if employee_ids is None:
            employee_ids = (
                [order["empleado_id"]]
                if order.get("empleado_id") is not None
                else []
            )
        service_ids = order.get("servicio_ids")
        if service_ids is None:
            service_ids = (
                [order["servicio_id"]]
                if order.get("servicio_id") is not None
                else []
            )
        order_service_prices = {
            service.get("servicio_id"): service.get("precio_unitario")
            for service in order.get("servicios", [])
            if isinstance(service, dict)
        }
        order["display"] = {
            "cliente_id": names["clientes"].get(
                order.get("cliente_id"),
                "No disponible",
            ),
            "empleado_ids": [
                names["empleados"].get(employee_id, "No disponible")
                for employee_id in employee_ids
            ] or ["Sin asignar"],
            "servicio_ids": [],
        }
        for service_id in service_ids:
            service_name = names["servicios"].get(service_id, "No disponible")
            service_price = order_service_prices.get(service_id)
            if service_price is not None:
                service_name += f" · precio {float(service_price):.2f}"
            order["display"]["servicio_ids"].append(service_name)

    return orders


def order_employee_ids(order):
    # Esta función admite el formato nuevo y el formato antiguo de asignación.
    employee_ids = order.get("empleado_ids")
    if employee_ids is not None:
        return employee_ids
    employee_id = order.get("empleado_id")
    return [employee_id] if employee_id is not None else []


# Página principal del sistema.
@app.get("/")
def serve_frontend():
    return FileResponse(FRONTEND_DIR / "index.html")

# Comprueba si el gateway está funcionando.
@app.get("/health")
def health_check():
    return {"status": "ok", "gateway": "running"}


@app.api_route(
    "/api/{service}/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
)
async def proxy(service: str, path: str, request: Request):
    # El gateway aplica los permisos antes de reenviar la solicitud al microservicio.
    request_path = request.url.path
    claims = None

    if request.method == "POST" and request_path in PUBLIC_POST_PATHS:
        pass
    else:
        claims = decode_bearer_token(request)
        role = claims.get("rol")

        if role == "administrador":
            pass
        elif role == "empleado":
            # Los empleados solo pueden consultar su perfil y trabajar con sus propias órdenes.
            allowed_profile_read = (
                service == "auth"
                and path == "auth/me"
                and request.method == "GET"
            )
            allowed_order_read = service == "ordenes" and request.method == "GET"
            allowed_order_update = service == "ordenes" and request.method == "PUT"
            if not (allowed_profile_read or allowed_order_read or allowed_order_update):
                raise HTTPException(
                    status_code=403,
                    detail="Los empleados solo pueden acceder a sus ordenes",
                )
            if allowed_order_update:
                order_path = path.strip("/").split("/")
                if (
                    len(order_path) != 2
                    or order_path[0] != "ordenes"
                    or not order_path[1].isdigit()
                ):
                    raise HTTPException(
                        status_code=403,
                        detail="Los empleados solo pueden editar ordenes existentes",
                    )

                    # Antes de editar se confirma que la orden exista y pertenezca al empleado.
                try:
                    current_order_response = requests.get(
                        f"{SERVICES['ordenes']}/ordenes/{order_path[1]}",
                        timeout=5,
                    )
                except requests.RequestException as exc:
                    raise HTTPException(
                        status_code=502,
                        detail=f"Error consultando la orden: {exc}",
                    )

                if current_order_response.status_code == 404:
                    raise HTTPException(status_code=404, detail="Orden no encontrada")
                if current_order_response.status_code != 200:
                    raise HTTPException(
                        status_code=502,
                        detail="No se pudo verificar la orden",
                    )

                employee_id = claims.get("empleado_id")
                current_order = current_order_response.json()
                if (
                    employee_id is None
                    or employee_id not in order_employee_ids(current_order)
                ):
                    raise HTTPException(
                        status_code=403,
                        detail="No puedes editar una orden que no esta asignada a ti",
                    )

                body = await request.body()
                try:
                    update_data = json.loads(body) if body else {}
                except (json.JSONDecodeError, UnicodeDecodeError):
                    raise HTTPException(status_code=400, detail="JSON de orden invalido")
                if not isinstance(update_data, dict):
                    raise HTTPException(
                        status_code=422,
                        detail="La actualizacion debe ser un objeto JSON",
                    )
                if "cliente_id" in update_data or (
                    "empleado_id" in update_data
                    and str(update_data["empleado_id"]) != str(employee_id)
                ):
                    raise HTTPException(
                        status_code=403,
                        detail="No puedes cambiar el cliente ni la asignacion de la orden",
                    )
                employee_editable_fields = {
                    "fecha_programada",
                    "estado",
                    "notas",
                }
                if set(update_data) - employee_editable_fields:
                    raise HTTPException(
                        status_code=403,
                        detail="Solo puedes cambiar fecha, estado y notas",
                    )
        else:
            raise HTTPException(status_code=403, detail="Rol no autorizado")

    # Se selecciona el microservicio destino según el primer segmento de la ruta.
    base_url = SERVICES.get(service)
    if not base_url:
        raise HTTPException(status_code=404, detail="Servicio no encontrado en el gateway")

    url = f"{base_url}/{path.lstrip('/')}"
    body = await request.body()
    # Se conserva la autorización y se eliminan encabezados propios del servidor web.
    headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() not in {"host", "content-length"}
    }

    try:
        # Reenvía la petición al microservicio correspondiente.
        resp = requests.request(
            method=request.method,
            url=url,
            params=request.query_params,
            data=body if body else None,
            headers=headers,
            timeout=5,
        )
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502, detail=f"Error conectando con {service}: {exc}"
        )

    if request.method == "GET" and service == "ordenes" and resp.status_code == 200:
        if claims is None:
            claims = decode_bearer_token(request)
        role = claims.get("rol")
        if role == "administrador":
            pass
        elif role == "empleado":
            # El empleado recibe únicamente las órdenes que tienen su identificador asignado.
            empleado_id = claims.get("empleado_id")
            if path in {"", "ordenes"}:
                data = [
                    orden
                    for orden in resp.json()
                    if empleado_id is not None
                    and empleado_id in order_employee_ids(orden)
                ]
                data = add_order_display_names(data)
                return Response(
                    content=json.dumps(data),
                    status_code=200,
                    media_type="application/json",
                )
            if empleado_id not in order_employee_ids(resp.json()):
                raise HTTPException(status_code=403, detail="No puedes consultar esta orden")
            order = add_order_display_names(resp.json())
            return Response(
                content=json.dumps(order),
                status_code=200,
                media_type="application/json",
            )

    # Devuelve al navegador la respuesta recibida del servicio.
    return Response(
        content=resp.content,
        status_code=resp.status_code,
        media_type=resp.headers.get("content-type"),
    )