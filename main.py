"""
CarPrice Analyzer - Backend API
FastAPI application para consultar precios de vehiculos en Republica Dominicana.
"""

import logging
import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, Query, Header, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from models.database import init_db, get_db
from models.vehicle import Vehicle
from services.price_service import PriceService
from services.price_aggregator import PriceAggregator
from services.bcrd_service import BCRDService
from scraper.supercarros import supercarros_scraper
from scraper.carrosrd import carrosrd_scraper

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# SEC-002: CORS configurado sin allow_credentials
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000,https://carprice-cotizador.vercel.app").split(",")

# SEC-003: Clave API para scraping
SCRAPER_API_KEY = os.getenv("SCRAPER_API_KEY", "changeme-scraper-key")

# SEC-001: Whitelist de campos permitidos para ordenar
ORDER_BY_WHITELIST = {"precio_usd", "año", "kilometraje", "fecha_publicacion"}
ORDER_DIR_WHITELIST = {"asc", "desc"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Iniciando CarPrice Analyzer API...")
    init_db()
    logger.info("Base de datos inicializada")
    yield
    logger.info("Cerrando aplicacion...")


app = FastAPI(
    title="CarPrice Analyzer API",
    description="API para consultar precios de vehiculos en Republica Dominicana",
    version="2.1.0",
    lifespan=lifespan,
)

# SEC-002: CORS restringido, allow_credentials=False
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in CORS_ORIGINS if o.strip()],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)


@app.get("/")
async def root():
    return {
        "message": "CarPrice Analyzer API v2.1",
        "docs": "/docs",
        "status": "online",
        "timestamp": datetime.now().isoformat(),
    }


@app.get("/api/tasa-cambio")
async def get_exchange_rate(force_refresh: bool = False):
    try:
        rate = BCRDService.get_current_rate(force_refresh=force_refresh)
        return {
            "success": True,
            "data": {
                "compra": rate['compra'],
                "venta": rate['venta'],
                "fecha": rate.get('fecha'),
                "fuente": "Banco Central de la Republica Dominicana (BCRD)",
            }
        }
    except Exception as e:
        logger.error(f"Error obteniendo tasa: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/precio-enriquecido")
async def get_enriched_price(
    marca: Optional[str] = Query(None, max_length=100),
    modelo: Optional[str] = Query(None, max_length=100),
    submodelo: Optional[str] = Query(None, max_length=200),
    año_desde: Optional[int] = Query(None, ge=1950, le=2035),
    año_hasta: Optional[int] = Query(None, ge=1950, le=2035),
    source: Optional[str] = Query(None),
    enable_dgii: bool = Query(True, description="Consultar DGII si hay pocos resultados"),
    enable_google: bool = Query(True, description="Consultar Google si hay muy pocos resultados"),
    db: Session = Depends(get_db),
):
    """
    Precio enriquecido con múltiples fuentes.
    
    Consulta las fuentes en orden de prioridad:
    1. SuperCarros.com y CarrosRD.com (BD local)
    2. DGII (si hay <= 3 resultados)
    3. Google Search (si hay <= 1 resultado)
    
    Devuelve estadísticas combinadas + metadata de fuentes usadas.
    """
    if año_desde and año_hasta and año_desde > año_hasta:
        raise HTTPException(status_code=400, detail="año_desde no puede ser mayor que año_hasta")
    try:
        rate = BCRDService.get_current_rate()
        result = PriceAggregator.get_enriched_prices(
            db=db, marca=marca, modelo=modelo, submodelo=submodelo,
            año_desde=año_desde, año_hasta=año_hasta, source=source,
            enable_dgii=enable_dgii, enable_google=enable_google,
        )
        # Agregar precios en DOP
        if result['cantidad'] > 0:
            tv = rate['venta']
            result['precio_promedio_dop'] = round(result['promedio'] * tv, 2)
            result['precio_minimo_dop'] = round(result['minimo'] * tv, 2)
            result['precio_maximo_dop'] = round(result['maximo'] * tv, 2)
            result['precio_mediana_dop'] = round(result['mediana'] * tv, 2)
            result['valor_minimo_seguro_dop'] = round(result.get('valor_minimo_seguro', 0) * tv, 2)
            result['valor_maximo_seguro_dop'] = round(result.get('valor_maximo_seguro', 0) * tv, 2)
        result['tasa_cambio'] = {'compra': rate['compra'], 'venta': rate['venta'], 'fecha': rate.get('fecha')}
        return {"success": True, "data": result}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error en precio enriquecido: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/precio-promedio")
async def get_average_price(
    marca: Optional[str] = Query(None, max_length=100),
    modelo: Optional[str] = Query(None, max_length=100),
    submodelo: Optional[str] = Query(None, max_length=200),
    año_desde: Optional[int] = Query(None, ge=1950, le=2035),
    año_hasta: Optional[int] = Query(None, ge=1950, le=2035),
    source: Optional[str] = Query(None, pattern="^(supercarros|carrosrd)$"),
    db: Session = Depends(get_db),
):
    # SEC-005: Validar rango de años
    if año_desde is not None and año_hasta is not None and año_desde > año_hasta:
        raise HTTPException(status_code=400, detail="año_desde no puede ser mayor que año_hasta")
    
    try:
        rate = BCRDService.get_current_rate()
        
        result = PriceService.calculate_average_price(
            db=db,
            marca=marca,
            modelo=modelo,
            submodelo=submodelo,
            año_desde=año_desde,
            año_hasta=año_hasta,
            source=source,
        )
        
        if result['cantidad'] > 0:
            tv = rate['venta']
            result['precio_promedio_dop'] = round(result['promedio'] * tv, 2)
            result['precio_minimo_dop'] = round(result['minimo'] * tv, 2)
            result['precio_maximo_dop'] = round(result['maximo'] * tv, 2)
            result['precio_mediana_dop'] = round(result['mediana'] * tv, 2)
            # Rango para seguros (±30% del promedio) en DOP
            result['valor_minimo_seguro_dop'] = round(result.get('valor_minimo_seguro', 0) * tv, 2)
            result['valor_maximo_seguro_dop'] = round(result.get('valor_maximo_seguro', 0) * tv, 2)
        
        result['tasa_cambio'] = {
            'compra': rate['compra'],
            'venta': rate['venta'],
            'fecha': rate.get('fecha'),
        }
        
        return {"success": True, "data": result}
        
    except Exception as e:
        logger.error(f"Error calculando precio promedio: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/vehiculos")
async def get_vehicles(
    marca: Optional[str] = Query(None, max_length=100),
    modelo: Optional[str] = Query(None, max_length=100),
    submodelo: Optional[str] = Query(None, max_length=200),
    año_desde: Optional[int] = Query(None, ge=1950, le=2035),
    año_hasta: Optional[int] = Query(None, ge=1950, le=2035),
    precio_desde: Optional[float] = Query(None, ge=0),
    precio_hasta: Optional[float] = Query(None, ge=0),
    source: Optional[str] = Query(None, pattern="^(supercarros|carrosrd)$"),
    condicion: Optional[str] = Query(None, pattern="^(Nuevo|Usado)$"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    order_by: str = Query("precio_usd"),
    order_dir: str = Query("asc"),
    db: Session = Depends(get_db),
):
    # SEC-001: Validar order_by y order_dir con whitelist
    if order_by not in ORDER_BY_WHITELIST:
        raise HTTPException(status_code=400, detail=f"order_by invalido. Permitidos: {ORDER_BY_WHITELIST}")
    if order_dir not in ORDER_DIR_WHITELIST:
        raise HTTPException(status_code=400, detail=f"order_dir invalido. Permitidos: {ORDER_DIR_WHITELIST}")
    
    # SEC-005: Validar rango de años
    if año_desde is not None and año_hasta is not None and año_desde > año_hasta:
        raise HTTPException(status_code=400, detail="año_desde no puede ser mayor que año_hasta")
    
    try:
        rate = BCRDService.get_current_rate()
        
        query = db.query(Vehicle).filter(Vehicle.activo == True)
        
        if marca:
            query = query.filter(Vehicle.marca.ilike(f"%{marca}%"))
        if modelo:
            query = query.filter(Vehicle.modelo.ilike(f"%{modelo}%"))
        if submodelo:
            query = query.filter(Vehicle.submodelo.ilike(f"%{submodelo}%"))
        if año_desde:
            query = query.filter(Vehicle.año >= año_desde)
        if año_hasta:
            query = query.filter(Vehicle.año <= año_hasta)
        if precio_desde:
            query = query.filter(Vehicle.precio_usd >= precio_desde)
        if precio_hasta:
            query = query.filter(Vehicle.precio_usd <= precio_hasta)
        if source:
            query = query.filter(Vehicle.source == source)
        if condicion:
            query = query.filter(Vehicle.condicion == condicion)
        
        total = query.count()
        
        # SEC-001: Ordenar usando getattr con columna verificada
        column = getattr(Vehicle, order_by, Vehicle.precio_usd)
        if order_dir == "desc":
            query = query.order_by(column.desc())
        else:
            query = query.order_by(column.asc())
        
        vehicles = query.offset(offset).limit(limit).all()
        
        vehicle_list = []
        for v in vehicles:
            v_dict = v.to_dict()
            v_dict['precio_dop'] = round(v.precio_usd * rate['venta'], 2)
            vehicle_list.append(v_dict)
        
        return {
            "success": True,
            "data": {
                "vehiculos": vehicle_list,
                "total": total,
                "limit": limit,
                "offset": offset,
                "tasa_cambio": {
                    'venta': rate['venta'],
                    'fecha': rate.get('fecha'),
                },
            },
        }
        
    except Exception as e:
        logger.error(f"Error obteniendo vehiculos: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/marcas")
async def get_brands(db: Session = Depends(get_db)):
    try:
        brands = PriceService.get_available_brands(db)
        return {"success": True, "data": brands}
    except Exception as e:
        logger.error(f"Error obteniendo marcas: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/marcas/{marca}/modelos")
async def get_models(marca: str, db: Session = Depends(get_db)):
    try:
        models = PriceService.get_available_models(db, marca)
        return {"success": True, "data": models}
    except Exception as e:
        logger.error(f"Error obteniendo modelos: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/marcas/{marca}/modelos/{modelo}/submodelos")
async def get_submodels(marca: str, modelo: str, db: Session = Depends(get_db)):
    try:
        submodels = PriceService.get_available_submodels(db, marca, modelo)
        return {"success": True, "data": submodels}
    except Exception as e:
        logger.error(f"Error obteniendo submodelos: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/distribucion-precios")
async def get_price_distribution(
    marca: Optional[str] = Query(None, max_length=100),
    modelo: Optional[str] = Query(None, max_length=100),
    año_desde: Optional[int] = Query(None, ge=1950, le=2035),
    año_hasta: Optional[int] = Query(None, ge=1950, le=2035),
    db: Session = Depends(get_db),
):
    try:
        distribution = PriceService.get_price_distribution(
            db=db, marca=marca, modelo=modelo, año_desde=año_desde, año_hasta=año_hasta,
        )
        return {"success": True, "data": distribution}
    except Exception as e:
        logger.error(f"Error obteniendo distribucion: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/comparar-fuentes")
async def compare_sources(
    marca: str = Query(..., max_length=100),
    modelo: Optional[str] = Query(None, max_length=100),
    año: Optional[int] = Query(None, ge=1950, le=2035),
    db: Session = Depends(get_db),
):
    try:
        comparison = PriceService.compare_sources(
            db=db, marca=marca, modelo=modelo, año=año,
        )
        return {"success": True, "data": comparison}
    except Exception as e:
        logger.error(f"Error comparando fuentes: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/precio-por-año")
async def get_price_by_year(
    marca: str = Query(..., max_length=100),
    modelo: Optional[str] = Query(None, max_length=100),
    db: Session = Depends(get_db),
):
    try:
        result = PriceService.get_price_by_year(db=db, marca=marca, modelo=modelo)
        return {"success": True, "data": result}
    except Exception as e:
        logger.error(f"Error obteniendo precio por año: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rango-años")
async def get_year_range(db: Session = Depends(get_db)):
    try:
        min_year, max_year = PriceService.get_year_range(db)
        return {"success": True, "data": {"minimo": min_year, "maximo": max_year}}
    except Exception as e:
        logger.error(f"Error obteniendo rango de años: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# SEC-003: Scraping protegido con X-API-Key
@app.post("/api/scrapear")
async def run_scraper(
    fuente: str = Query(..., pattern="^(supercarros|carrosrd|ambas)$"),
    marca: Optional[str] = Query(None, max_length=100),
    modelo: Optional[str] = Query(None, max_length=100),
    max_resultados: int = Query(50, ge=1, le=200),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
):
    if not x_api_key or not secrets.compare_digest(x_api_key, SCRAPER_API_KEY):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-API-Key invalido o ausente"
        )
    
    try:
        results = {
            "timestamp": datetime.now().isoformat(),
            "fuentes": {},
        }
        
        if fuente in ["supercarros", "ambas"]:
            logger.info(f"Scrapeando SuperCarros - Marca: {marca}, Modelo: {modelo}")
            vehicles = supercarros_scraper.search_vehicles(
                marca=marca, modelo=modelo, max_results=max_resultados,
            )
            # PRO-002: Persistir en base de datos
            if vehicles:
                supercarros_scraper.save_to_db(vehicles)
            results["fuentes"]["supercarros"] = {
                "vehiculos_encontrados": len(vehicles),
                "muestra": vehicles[:5] if vehicles else [],
            }
        
        if fuente in ["carrosrd", "ambas"]:
            logger.info(f"Scrapeando CarrosRD - Marca: {marca}, Modelo: {modelo}")
            vehicles = carrosrd_scraper.search_vehicles(
                marca=marca, modelo=modelo, max_results=max_resultados,
            )
            if vehicles:
                carrosrd_scraper.save_to_db(vehicles)
            results["fuentes"]["carrosrd"] = {
                "vehiculos_encontrados": len(vehicles),
                "muestra": vehicles[:5] if vehicles else [],
            }
        
        return {"success": True, "data": results}
        
    except Exception as e:
        logger.error(f"Error en scraping: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "2.1.0",
    }


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True, log_level="info")
