"""
Servicio para gestionar la tasa de cambio del BCRD.
Mantiene la tasa actualizada y proporciona funciones de conversion.
LOG-003: Cache con datetime completo.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Optional
from sqlalchemy.orm import Session

from models.database import SessionLocal
from models.vehicle import ExchangeRate
from scraper.bcrd import get_current_rate

logger = logging.getLogger(__name__)


class BCRDService:
    """Servicio para gestionar tasas de cambio"""
    
    _cached_rate: Optional[Dict] = None
    _cache_timestamp: Optional[datetime] = None
    _cache_duration = timedelta(hours=1)
    
    @classmethod
    def get_current_rate(cls, force_refresh: bool = False) -> Dict:
        """Obtiene la tasa de cambio actual con cache."""
        # Verificar cache
        if not force_refresh and cls._is_cache_valid():
            logger.debug("Usando tasa en cache")
            return cls._cached_rate
        
        # Intentar obtener de la base de datos
        if not force_refresh:
            db_rate = cls._get_last_db_rate()
            if db_rate and cls._is_db_rate_fresh(db_rate):
                cls._cached_rate = db_rate
                cls._cache_timestamp = datetime.now()
                return db_rate
        
        # Consultar fuente externa
        try:
            rate = get_current_rate()
            
            # Guardar en base de datos
            cls._save_rate_to_db(rate)
            
            # Actualizar cache
            cls._cached_rate = rate
            cls._cache_timestamp = datetime.now()
            
            logger.info(f"Tasa actualizada: Venta={rate['venta']}, Compra={rate['compra']}")
            return rate
            
        except Exception as e:
            logger.error(f"Error obteniendo tasa: {e}")
            # Usar cache aunque haya expirado
            if cls._cached_rate:
                return cls._cached_rate
            # Usar tasa por defecto
            return {
                'compra': 58.9769,
                'venta': 59.6897,
                'fecha': datetime.now().strftime('%Y-%m-%d'),
                'source': 'fallback'
            }
    
    @classmethod
    def convert_usd_to_dop(cls, usd_amount: float) -> float:
        """Convierte USD a DOP usando la tasa de venta."""
        rate = cls.get_current_rate()
        return round(usd_amount * rate['venta'], 2)
    
    @classmethod
    def convert_dop_to_usd(cls, dop_amount: float) -> float:
        """Convierte DOP a USD usando la tasa de compra."""
        rate = cls.get_current_rate()
        return round(dop_amount / rate['compra'], 2)
    
    @classmethod
    def get_rate_for_display(cls) -> Dict:
        """Obtiene la tasa formateada para mostrar en el frontend."""
        rate = cls.get_current_rate()
        return {
            'compra': round(rate['compra'], 4),
            'venta': round(rate['venta'], 4),
            'fecha': rate.get('fecha', datetime.now().strftime('%Y-%m-%d')),
            'fuente': 'Banco Central de la Republica Dominicana (BCRD)',
        }
    
    @classmethod
    def _is_cache_valid(cls) -> bool:
        """Verifica si el cache es valido."""
        if cls._cached_rate is None or cls._cache_timestamp is None:
            return False
        return datetime.now() - cls._cache_timestamp < cls._cache_duration
    
    @classmethod
    def _is_db_rate_fresh(cls, rate: Dict) -> bool:
        """Verifica si la tasa de la BD es reciente (menos de 2 horas)."""
        try:
            # LOG-003: Usar datetime completo en vez de solo fecha
            rate_timestamp = rate.get('timestamp')
            if rate_timestamp and isinstance(rate_timestamp, datetime):
                return (datetime.now() - rate_timestamp) < timedelta(hours=2)
            # Fallback a fecha
            rate_date = datetime.strptime(rate.get('fecha', ''), '%Y-%m-%d')
            return (datetime.now() - rate_date) < timedelta(hours=2)
        except (ValueError, TypeError):
            return False
    
    @classmethod
    def _get_last_db_rate(cls) -> Optional[Dict]:
        """Obtiene la ultima tasa guardada en la base de datos."""
        db = SessionLocal()
        try:
            last_rate = db.query(ExchangeRate).order_by(ExchangeRate.fecha_registro.desc()).first()
            if last_rate:
                return {
                    'compra': last_rate.tasa_compra,
                    'venta': last_rate.tasa_venta,
                    'fecha': last_rate.fecha.strftime('%Y-%m-%d') if last_rate.fecha else None,
                    'timestamp': last_rate.fecha_registro or last_rate.fecha,
                    'source': 'database'
                }
        except Exception as e:
            logger.error(f"Error leyendo tasa de BD: {e}")
        finally:
            db.close()
        return None
    
    @classmethod
    def _save_rate_to_db(cls, rate: Dict):
        """Guarda la tasa en la base de datos."""
        db = SessionLocal()
        try:
            exchange_rate = ExchangeRate(
                tasa_compra=rate['compra'],
                tasa_venta=rate['venta'],
                fecha=datetime.now(),
                fuente=rate.get('source', 'BCRD')
            )
            db.add(exchange_rate)
            db.commit()
            logger.debug("Tasa guardada en base de datos")
        except Exception as e:
            logger.error(f"Error guardando tasa: {e}")
            db.rollback()
        finally:
            db.close()
