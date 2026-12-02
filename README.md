# Sistema de Gestion de Jardineria

Aplicacion basada en microservicios para administrar clientes, empleados,servicios y ordenes de trabajo. Los componentes se comunican mediante REST API
y se ejecutan conjuntamente con Docker Compose.

## Tecnologias

- Python
- FastAPI
- PostgreSQL
- Docker
- Docker Compose
- REST API
- Git

## Requisitos

- Docker Engine
- Docker Compose
- Git

Para verificar los requisitos:

```bash
docker --version
docker compose version
git --version
```

## Instalacion

Clonar el repositorio y entrar al directorio del proyecto:

```bash
git clone https://github.com/virgilio-jose/api_jardineria.git
cd api_jardineria
```

El proyecto incluye el archivo `.env` utilizado por Docker Compose. Antes de
ejecutarlo en otro equipo o entorno, revise sus valores y cambie las claves
secretas:

```dotenv
POSTGRES_USER=postgres
POSTGRES_PASSWORD=cambiar-password

DB_CLIENTES=db_clientes
DB_EMPLEADOS=db_empleados
DB_SERVICIOS=db_servicios
DB_ORDENES=db_ordenes
DB_AUTH=db_auth

CLIENTES_DATABASE_URL=postgresql://postgres:cambiar-password@db-clientes:5432/db_clientes
EMPLEADOS_DATABASE_URL=postgresql://postgres:cambiar-password@db-empleados:5432/db_empleados
SERVICIOS_DATABASE_URL=postgresql://postgres:cambiar-password@db-servicios:5432/db_servicios
ORDENES_DATABASE_URL=postgresql://postgres:cambiar-password@db-ordenes:5432/db_ordenes
AUTH_DATABASE_URL=postgresql://postgres:cambiar-password@db-auth:5432/db_auth

CLIENTES_SERVICE_URL=http://service-clientes:8000
EMPLEADOS_SERVICE_URL=http://service-empleados:8000
SERVICIOS_SERVICE_URL=http://service-servicios:8000
AUTH_SERVICE_URL=http://service-auth:8000

AUTH_SECRET_KEY=cambiar-clave-secreta
AUTH_JWT_ALGORITHM=HS256
AUTH_JWT_EXPIRATION_MINUTES=60

ADMIN_EMAIL=admin@jardineria.com
ADMIN_PASSWORD=cambiar-password-administrador
```

Las bases de datos y las direcciones internas deben coincidir con los nombres
de los servicios definidos en `docker-compose.yml`.

## Ejecucion

Desde la raiz del proyecto, construir las imagenes y levantar todos los
contenedores:

```bash
docker compose up -d --build
```

Comprobar el estado de los contenedores:

```bash
docker compose ps
```

Abrir la aplicacion web:

```text
http://localhost:8000
```

Abrir la documentacion Swagger del API Gateway:

```text
http://localhost:8000/docs
```

Comprobar el estado del gateway:

```bash
curl http://localhost:8000/health
```

## Credenciales iniciales

Si se configuraron `ADMIN_EMAIL` y `ADMIN_PASSWORD` en `.env`, el microservicio
de autenticacion crea el administrador al iniciar.

Ejemplo, de acuerdo con los valores del proyecto:

```text
Correo: admin@jardineria.com
Contraseña: AdminSeguro123
```

Por seguridad, cambiar estos valores antes de ejecutar una instalacion real.

## Uso de la aplicacion

El administrador puede iniciar sesion y gestionar:

- Clientes.
- Empleados.
- Servicios.
- Ordenes de trabajo.
- Cuentas y contraseñas de empleados.

Las ordenes se pueden filtrar por cliente, servicios, empleados y estado.
Por esta razon, el historial de servicios asociados a un cliente puede consultarse
desde la pestaña de **Ordenes** seleccionando ese cliente en el filtro.

Un empleado puede iniciar sesion y consultar las ordenes a las que esta
asignado, ademas de actualizar la fecha, el estado y las notas de esas ordenes
dentro de los permisos configurados.

## Servicios Docker

La solucion contiene los siguientes componentes:

- `postgres_clientes`: base de datos de clientes.
- `postgres_empleados`: base de datos de empleados.
- `postgres_servicios`: base de datos de servicios.
- `postgres_ordenes`: base de datos de ordenes.
- `postgres_auth`: base de datos de usuarios y autenticacion.
- `api_clientes`: microservicio de clientes.
- `api_empleados`: microservicio de empleados.
- `api_servicios`: microservicio de servicios.
- `api_ordenes`: microservicio de ordenes.
- `api_auth`: microservicio de autenticacion.
- `api_gateway`: entrada principal y frontend web.

## Puertos

| Componente | Puerto local |
|---|---|
| API Gateway y frontend | 8000 |
| PostgreSQL clientes | 5432 |
| PostgreSQL empleados | 5433 |
| PostgreSQL servicios | 5434 |
| PostgreSQL ordenes | 5435 |
| PostgreSQL autenticacion | 5436 |

## Comandos utiles

Ver los registros de todos los contenedores:

```bash
docker compose logs -f
```

Ver los registros de un servicio:

```bash
docker compose logs -f api_gateway
docker compose logs -f service-ordenes
```

Detener los contenedores sin eliminar los datos:

```bash
docker compose stop
```

Reanudar los contenedores detenidos:

```bash
docker compose start
```

Detener y eliminar contenedores y redes:

```bash
docker compose down
```

Detener, eliminar contenedores y borrar los datos persistentes:

```bash
docker compose down -v
```

Después de modificar el código o los Dockerfiles, reconstruir la aplicación:

```bash
docker compose up -d --build
```

## API REST

Las rutas principales se acceden a través del gateway usando el prefijo
`/api/{microservicio}`:

| Recurso | Ruta base |
|---|---|
| Clientes | `/api/clientes/clientes` |
| Empleados | `/api/empleados/empleados` |
| Servicios | `/api/servicios/servicios` |
| Ordenes | `/api/ordenes/ordenes` |
| Autenticacion | `/api/auth/auth` |

La autenticacion se realiza enviando el token obtenido al iniciar sesion:

```http
Authorization: Bearer <token>
```