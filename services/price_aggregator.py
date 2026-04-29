"""
Servicio de agregación de precios de múltiples fuentes.

Jerarquía de fuentes:
  1. SuperCarros.com  (fuente principal)
  2. CarrosRD.com     (fuente principal)
  3. DGII             (fuente complementaria - valores fiscales oficiales)
  4. Google Search    (fuente auxiliar - cuando hay pocos resultados)

La lógica es:
  - Siempre consultar las fuentes principales (BD local con datos de SuperCarros/CarrosRD)
  - Si hay <= 3 resultados, consultar DGII como complemento
  - Si aún hay <= 1 resultado, consultar Google como último recurso
  - Combinar todos los resultados y recalcular estadísticas
"""

import logging
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from services.price_service import PriceService
from services.bcrd_service import BCRDService

logger = logging.getLogger(__name__)

# Mínimo de resultados antes de buscar en fuentes complementarias
MIN_RESULTS_DGII = 3      # DGII se activa cuando hay <= 3 resultados
MIN_RESULTS_GOOGLE = 1    # Google se activa cuando hay <= 1 resultado


class PriceAggregator:
    """Agrega precios de múltiples fuentes con fallback progresivo."""

    @staticmethod
    def get_enriched_prices(
        db: Session,
        marca: Optional[str] = None,
        modelo: Optional[str] = None,
        submodelo: Optional[str] = None,
        año_desde: Optional[int] = None,
        año_hasta: Optional[int] = None,
        source: Optional[str] = None,
        enable_dgii: bool = True,
        enable_google: bool = True,
    ) -> Dict:
        """
        Obtiene precios enriquecidos con múltiples fuentes.
        
        1. Consulta la BD local (SuperCarros + CarrosRD)
        2. Si hay pocos resultados y enable_dgii=True, consulta DGII
        3. Si aún hay pocos y enable_google=True, consulta Google
        4. Combina todo y recalcula estadísticas
        
        Returns:
            Dict con estadísticas, vehículos y metadata de fuentes usadas
        """
        # Paso 1: Consulta principal (BD local)
        result = PriceService.calculate_average_price(
            db=db, marca=marca, modelo=modelo, submodelo=submodelo,
            año_desde=año_desde, año_hasta=año_hasta, source=source,
        )

        fuentes_usadas = ['supercarros', 'carrosrd']
        fuentes_complementarias = []

        # Paso 2: Si hay pocos resultados, consultar DGII
        if enable_dgii and result['cantidad'] <= MIN_RESULTS_DGII and marca:
            dgii_vehicles = PriceAggregator._fetch_dgii(marca, modelo, año_desde, submodelo)
            if dgii_vehicles:
                rate = BCRDService.get_current_rate()
                # Filtrar por submodelo si fue especificado
                if submodelo:
                    dgii_vehicles = [v for v in dgii_vehicles 
                                     if not v.get('submodelo') or submodelo.lower() in v.get('submodelo', '').lower()]
                # Convertir precios DGII (DOP) a USD usando tasa de compra
                for v in dgii_vehicles:
                    if v.get('precio_dop', 0) > 0 and v.get('precio_usd', 0) == 0:
                        v['precio_usd'] = round(v['precio_dop'] / rate['compra'], 2)

                fuentes_complementarias.append({
                    'fuente': 'DGII',
                    'tipo': 'Tasación fiscal oficial',
                    'cantidad': len(dgii_vehicles),
                    'nota': 'Valores de referencia de la Dirección General de Impuestos Internos',
                })
                result = PriceAggregator._merge_results(result, dgii_vehicles)
                fuentes_usadas.append('dgii')

        # Paso 3: Si aún hay pocos, consultar Google
        if enable_google and result['cantidad'] <= MIN_RESULTS_GOOGLE and marca:
            google_vehicles = PriceAggregator._fetch_google(marca, modelo, año_desde, submodelo)
            if google_vehicles:
                rate = BCRDService.get_current_rate()
                # Filtrar por submodelo si fue especificado
                if submodelo:
                    google_vehicles = [v for v in google_vehicles
                                       if not v.get('submodelo') or submodelo.lower() in v.get('submodelo', '').lower()]
                # Convertir precios DOP a USD usando tasa de compra
                for v in google_vehicles:
                    if v.get('precio_dop', 0) > 0 and v.get('precio_usd', 0) == 0:
                        v['precio_usd'] = round(v['precio_dop'] / rate['compra'], 2)

                fuentes_complementarias.append({
                    'fuente': 'Google Search',
                    'tipo': 'Referencia web complementaria',
                    'cantidad': len(google_vehicles),
                    'nota': 'Precios encontrados en búsqueda web como referencia adicional',
                })
                result = PriceAggregator._merge_results(result, google_vehicles)
                fuentes_usadas.append('google')

        # Agregar metadata de fuentes
        result['fuentes_consultadas'] = fuentes_usadas
        result['fuentes_complementarias'] = fuentes_complementarias
        result['busqueda_enriquecida'] = len(fuentes_complementarias) > 0

        return result

    @staticmethod
    def _fetch_dgii(marca: str, modelo: Optional[str], año: Optional[int], submodelo: Optional[str] = None) -> List[Dict]:
        """
        Consulta la DGII en todas las categorías disponibles:
        - Vehículos Livianos
        - Vehículos Pesados
        - Camiones y Autobuses
        
        Portal: https://dgii.gov.do/vehiculosMotor/consultas/Paginas/default.aspx
        """
        try:
            from scraper.dgii import dgii_scraper
            return dgii_scraper.search_vehicles(
                marca=marca, modelo=modelo, año=año, max_results=20,
                categorias=['livianos', 'pesados', 'camiones'],
            )
        except Exception as e:
            logger.warning(f"Error consultando DGII: {e}")
            return []

    @staticmethod
    def _fetch_google(marca: str, modelo: Optional[str], año: Optional[int], submodelo: Optional[str] = None) -> List[Dict]:
        """Consulta Google con manejo de errores."""
        try:
            from scraper.google_search import google_vehicle_search
            return google_vehicle_search.search_prices(
                marca=marca, modelo=modelo, submodelo=submodelo, año=año, max_results=15,
            )
        except Exception as e:
            logger.warning(f"Error consultando Google: {e}")
            return []

    @staticmethod
    def _merge_results(base_result: Dict, new_vehicles: List[Dict]) -> Dict:
        """
        Combina resultados de fuentes complementarias con los existentes.
        Recalcula estadísticas con todos los precios disponibles.
        """
        import statistics as stats_module

        # Obtener precios existentes
        existing_prices = [v['precio_usd'] for v in base_result.get('vehiculos', []) if v.get('precio_usd', 0) > 0]

        # Agregar precios nuevos (solo los válidos en USD)
        new_prices = [v['precio_usd'] for v in new_vehicles if v.get('precio_usd', 0) > 0]

        all_prices = existing_prices + new_prices
        if not all_prices:
            return base_result

        all_prices.sort()
        n = len(all_prices)
        promedio = sum(all_prices) / n

        # Agregar vehículos complementarios a la lista
        for v in new_vehicles:
            if v.get('precio_usd', 0) > 0:
                base_result['vehiculos'].append({
                    'id': 0,
                    'source': v.get('source', 'complementaria'),
                    'marca': v.get('marca', ''),
                    'modelo': v.get('modelo', ''),
                    'submodelo': v.get('submodelo', ''),
                    'año': v.get('año', 0),
                    'precio_usd': v['precio_usd'],
                    'condicion': v.get('condicion', 'Referencia'),
                    'tipo_valor': v.get('tipo_valor', 'referencia'),
                })

        # Recalcular estadísticas
        from services.price_service import _percentile
        mediana = _percentile(all_prices, 0.5)
        q1 = _percentile(all_prices, 0.25)
        q3 = _percentile(all_prices, 0.75)
        std_dev = stats_module.pstdev(all_prices) if n > 1 else 0.0

        base_result.update({
            'promedio': round(promedio, 2),
            'minimo': round(all_prices[0], 2),
            'maximo': round(all_prices[-1], 2),
            'mediana': round(mediana, 2),
            'desviacion_estandar': round(std_dev, 2),
            'cantidad': n,
            'rango_intercuartil': {
                'q1': round(q1, 2),
                'q3': round(q3, 2),
                'iqr': round(q3 - q1, 2),
            },
            'valor_minimo_seguro': round(promedio * 0.70, 2),
            'valor_maximo_seguro': round(promedio * 1.30, 2),
        })

        return base_result
