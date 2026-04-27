# CarPrice Analyzer - Backend

Backend API para CarPrice Analyzer. Proporciona endpoints para consultar precios de vehiculos en Republica Dominicana con datos actualizados de SuperCarros.com y CarrosRD.com, y tasa de cambio del BCRD.

## Tecnologias

- **FastAPI** - Framework web de alto rendimiento
- **SQLAlchemy** - ORM para base de datos
- **SQLite** - Base de datos (cambiar a PostgreSQL en produccion)
- **BeautifulSoup** - Web scraping
- **Requests** - Cliente HTTP

## Requisitos

- Python 3.11+
- pip

## Instalacion

```bash
# Crear entorno virtual
python -m venv venv

# Activar entorno virtual
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Instalar dependencias
pip install -r requirements.txt
```

## Ejecucion

```bash
# Iniciar servidor de desarrollo
python main.py

# O con uvicorn directamente
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

El servidor estara disponible en `http://localhost:8000`

## Documentacion API

Una vez iniciado el servidor, la documentacion esta disponible en:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Endpoints Principales

### Tasa de Cambio BCRD
```
GET /api/tasa-cambio
```
Obtiene la tasa de cambio USD/DOP del Banco Central.

### Precio Promedio
```
GET /api/precio-promedio?marca=Toyota&modelo=Corolla&año_desde=2020&año_hasta=2024
```
Calcula estadisticas de precios segun filtros.

### Listar Vehiculos
```
GET /api/vehiculos?marca=Toyota&limit=100&offset=0
```
Obtiene lista de vehiculos con paginacion.

### Marcas Disponibles
```
GET /api/marcas
```
Lista todas las marcas disponibles.

### Modelos por Marca
```
GET /api/marcas/{marca}/modelos
```
Lista modelos para una marca especifica.

### Submodelos
```
GET /api/marcas/{marca}/modelos/{modelo}/submodelos
```
Lista submodelos para una marca y modelo.

### Ejecutar Scraper
```
POST /api/scrapear?fuente=ambas&marca=Toyota&max_resultados=50
```
Ejecuta el scraper para obtener datos actualizados.

## Variables de Entorno

| Variable | Descripcion | Default |
|----------|-------------|---------|
| `DATABASE_URL` | URL de la base de datos | `sqlite:///./carprice.db` |
| `PORT` | Puerto del servidor | `8000` |
| `HOST` | Host del servidor | `0.0.0.0` |
| `LOG_LEVEL` | Nivel de logging | `info` |

## Estructura del Proyecto

```
backend/
├── main.py                 # Aplicacion FastAPI
├── requirements.txt        # Dependencias
├── models/
│   ├── __init__.py
│   ├── database.py         # Configuracion DB
│   └── vehicle.py          # Modelos SQLAlchemy
├── scraper/
│   ├── __init__.py
│   ├── bcrd.py             # Scraper BCRD
│   ├── supercarros.py      # Scraper SuperCarros
│   └── carrosrd.py         # Scraper CarrosRD
└── services/
    ├── __init__.py
    ├── price_service.py    # Logica de precios
    └── bcrd_service.py     # Servicio BCRD
```

## Notas

- El scraper funciona mejor durante horas de bajo trafico
- Los sitios web pueden bloquear requests frecuentes
- Se recomienda usar delays entre requests (implementado)
- La tasa BCRD se cachea por 1 hora

## Despliegue en Produccion

### Requisitos
- PostgreSQL
- Gunicorn + Uvicorn workers
- Nginx (reverse proxy)

### Comando de produccion
```bash
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```
