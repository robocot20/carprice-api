"""
Servicio para calculo de precios de vehiculos.
Compatible con SQLite y PostgreSQL.

Cambios respecto a v2.2 original:
- Rango de seguros: valor_minimo_seguro = promedio×0.70, valor_maximo_seguro = promedio×1.30
- Una sola query SQL para evitar race conditions
- Excluye vehiculos con precio <= 0
- Porcentajes de distribucion suman exactamente 100%
- Comparacion entre fuentes usa base neutral (promedio combinado)
"""

import logging
import statistics
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from sqlalchemy import func
from sqlalchemy.orm import Session

from models.vehicle import Vehicle

logger = logging.getLogger(__name__)


def _percentile(vals: list, p: float) -> float:
    """Percentil con interpolacion lineal (equivalente a percentile_cont)."""
    if not vals:
        return 0.0
    n = len(vals)
    if n == 1:
        return vals[0]
    idx = p * (n - 1)
    lo = int(idx)
    hi = min(lo + 1, n - 1)
    frac = idx - lo
    return vals[lo] + frac * (vals[hi] - vals[lo])


class PriceService:

    @staticmethod
    def calculate_average_price(
        db: Session,
        marca: Optional[str] = None,
        modelo: Optional[str] = None,
        submodelo: Optional[str] = None,
        año_desde: Optional[int] = None,
        año_hasta: Optional[int] = None,
        source: Optional[str] = None,
    ) -> Dict:
        """
        Calcula estadisticas de precios.
        
        Incluye rango para seguros:
          valor_minimo_seguro = promedio * 0.70  (30% menos)
          valor_maximo_seguro = promedio * 1.30  (30% mas)
        """
        query = db.query(Vehicle).filter(
            Vehicle.activo == True,
            Vehicle.precio_usd > 0   # Excluir precios invalidos
        )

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
        if source:
            query = query.filter(Vehicle.source == source)

        # UNA sola query: evita race conditions entre stats y lista
        vehicles = query.order_by(Vehicle.precio_usd).all()
        precios = [v.precio_usd for v in vehicles]

        if not precios:
            return {
                'promedio': 0, 'minimo': 0, 'maximo': 0, 'mediana': 0,
                'cantidad': 0, 'desviacion_estandar': 0,
                'rango_intercuartil': {'q1': 0, 'q3': 0, 'iqr': 0},
                'valor_minimo_seguro': 0, 'valor_maximo_seguro': 0,
                'vehiculos': [],
            }

        n = len(precios)
        promedio = sum(precios) / n
        mediana = _percentile(precios, 0.5)
        q1 = _percentile(precios, 0.25)
        q3 = _percentile(precios, 0.75)
        std_dev = statistics.pstdev(precios) if n > 1 else 0.0

        return {
            'promedio': round(promedio, 2),
            'minimo': round(precios[0], 2),
            'maximo': round(precios[-1], 2),
            'mediana': round(mediana, 2),
            'desviacion_estandar': round(std_dev, 2),
            'cantidad': n,
            'rango_intercuartil': {
                'q1': round(q1, 2),
                'q3': round(q3, 2),
                'iqr': round(q3 - q1, 2),
            },
            # Rango para seguros: ±30% del promedio
            'valor_minimo_seguro': round(promedio * 0.70, 2),
            'valor_maximo_seguro': round(promedio * 1.30, 2),
            'vehiculos': [v.to_dict() for v in vehicles],
        }

    @staticmethod
    def get_price_distribution(
        db: Session,
        marca: Optional[str] = None,
        modelo: Optional[str] = None,
        año_desde: Optional[int] = None,
        año_hasta: Optional[int] = None,
    ) -> List[Dict]:
        query = db.query(Vehicle).filter(Vehicle.activo == True, Vehicle.precio_usd > 0)
        if marca:
            query = query.filter(Vehicle.marca.ilike(f"%{marca}%"))
        if modelo:
            query = query.filter(Vehicle.modelo.ilike(f"%{modelo}%"))
        if año_desde:
            query = query.filter(Vehicle.año >= año_desde)
        if año_hasta:
            query = query.filter(Vehicle.año <= año_hasta)

        precios = [r[0] for r in query.with_entities(Vehicle.precio_usd).all()]
        if not precios:
            return []

        total = len(precios)
        ranges = [
            (0, 10000, 'Menos de $10,000'), (10000, 15000, '$10,000 - $15,000'),
            (15000, 20000, '$15,000 - $20,000'), (20000, 25000, '$20,000 - $25,000'),
            (25000, 30000, '$25,000 - $30,000'), (30000, 40000, '$30,000 - $40,000'),
            (40000, 50000, '$40,000 - $50,000'), (50000, 75000, '$50,000 - $75,000'),
            (75000, 100000, '$75,000 - $100,000'), (100000, float('inf'), 'Mas de $100,000'),
        ]

        dist = []
        for lo, hi, label in ranges:
            count = sum(1 for p in precios if lo <= p < hi)
            if count > 0:
                dist.append({'rango': label, 'cantidad': count, 'porcentaje': round(count / total * 100, 1)})

        # Ajustar redondeo para sumar 100%
        if dist:
            diff = round(100.0 - sum(d['porcentaje'] for d in dist), 1)
            if diff != 0:
                idx = max(range(len(dist)), key=lambda i: dist[i]['cantidad'])
                dist[idx]['porcentaje'] = round(dist[idx]['porcentaje'] + diff, 1)

        return dist

    @staticmethod
    def get_price_by_year(db: Session, marca: str, modelo: Optional[str] = None) -> List[Dict]:
        query = db.query(Vehicle).filter(Vehicle.activo == True, Vehicle.precio_usd > 0, Vehicle.marca.ilike(f"%{marca}%"))
        if modelo:
            query = query.filter(Vehicle.modelo.ilike(f"%{modelo}%"))
        result = query.with_entities(Vehicle.año, func.avg(Vehicle.precio_usd).label('promedio'), func.count(Vehicle.id).label('cantidad')).group_by(Vehicle.año).order_by(Vehicle.año).all()
        return [{'año': r.año, 'promedio': round(r.promedio, 2), 'cantidad': r.cantidad} for r in result]

    @staticmethod
    def compare_sources(db: Session, marca: str, modelo: Optional[str] = None, año: Optional[int] = None) -> Dict:
        """Compara fuentes usando promedio combinado como base neutral."""
        comparison = {}
        for source in ['supercarros', 'carrosrd']:
            query = db.query(Vehicle).filter(Vehicle.activo == True, Vehicle.precio_usd > 0, Vehicle.source == source, Vehicle.marca.ilike(f"%{marca}%"))
            if modelo:
                query = query.filter(Vehicle.modelo.ilike(f"%{modelo}%"))
            if año:
                query = query.filter(Vehicle.año == año)
            r = query.with_entities(func.avg(Vehicle.precio_usd).label('promedio'), func.min(Vehicle.precio_usd).label('minimo'), func.max(Vehicle.precio_usd).label('maximo'), func.count(Vehicle.id).label('cantidad')).first()
            comparison[source] = {
                'promedio': round(r.promedio, 2) if r.promedio else 0,
                'minimo': round(r.minimo, 2) if r.minimo else 0,
                'maximo': round(r.maximo, 2) if r.maximo else 0,
                'cantidad': r.cantidad,
            }
        sc, cr = comparison['supercarros']['promedio'], comparison['carrosrd']['promedio']
        if sc > 0 and cr > 0:
            diff = sc - cr
            base = (sc + cr) / 2
            comparison['diferencia_usd'] = round(diff, 2)
            comparison['diferencia_porcentaje'] = round((diff / base) * 100, 1)
            comparison['fuente_mas_barata'] = 'supercarros' if sc < cr else 'carrosrd'
        elif sc > 0 or cr > 0:
            comparison['nota'] = 'Solo una fuente tiene datos'
        return comparison

    @staticmethod
    def get_available_brands(db: Session) -> List[str]:
        return [b[0] for b in db.query(Vehicle.marca).filter(Vehicle.activo == True).distinct().order_by(Vehicle.marca).all() if b[0]]

    @staticmethod
    def get_available_models(db: Session, marca: str) -> List[str]:
        return [m[0] for m in db.query(Vehicle.modelo).filter(Vehicle.activo == True, Vehicle.marca.ilike(f"%{marca}%")).distinct().order_by(Vehicle.modelo).all() if m[0]]

    @staticmethod
    def get_available_submodels(db: Session, marca: str, modelo: str) -> List[str]:
        return [s[0] for s in db.query(Vehicle.submodelo).filter(Vehicle.activo == True, Vehicle.marca.ilike(f"%{marca}%"), Vehicle.modelo.ilike(f"%{modelo}%")).distinct().order_by(Vehicle.submodelo).all() if s[0]]

    @staticmethod
    def get_year_range(db: Session) -> Tuple[int, int]:
        r = db.query(Vehicle).filter(Vehicle.activo == True).with_entities(func.min(Vehicle.año), func.max(Vehicle.año)).first()
        return (r[0] or 2008, r[1] or datetime.now().year) if r else (2008, datetime.now().year)
