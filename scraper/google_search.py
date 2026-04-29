"""
Buscador complementario de precios de vehículos via Google Search.
Se usa como fuente auxiliar cuando SuperCarros, CarrosRD y DGII
no tienen suficientes resultados.

Busca precios de vehículos en el mercado dominicano.

Formato principal de query: "Precio en República Dominicana [Marca] [Modelo] [Submodelo] [Año]"
Este formato devuelve resultados directos de CarrosRD, SuperCarros,
MercadoLibre RD y dealers con precios en USD en los títulos.
"""

import requests
import logging
import re
from datetime import datetime
from typing import List, Dict, Optional
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


class GoogleVehicleSearch:
    """Busca precios de vehículos en Google como fuente auxiliar."""

    SEARCH_URL = "https://www.google.com/search"

    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,*/*',
        'Accept-Language': 'es-DO,es;q=0.9',
    }

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def search_prices(
        self,
        marca: str,
        modelo: Optional[str] = None,
        submodelo: Optional[str] = None,
        año: Optional[int] = None,
        max_results: int = 20,
    ) -> List[Dict]:
        """
        Busca precios de vehículos en Google enfocado en RD.
        
        Genera queries como:
          "Toyota Corolla 2022 precio República Dominicana USD"
          "Honda CR-V 2020 venta Santo Domingo"
        
        Returns:
            Lista de vehículos con precios encontrados
        """
        queries = self._build_queries(marca, modelo, año, submodelo)
        all_results = []

        for query in queries[:3]:  # Máximo 3 queries para no abusar
            try:
                results = self._execute_search(query, max_results)
                all_results.extend(results)
                if len(all_results) >= max_results:
                    break
            except Exception as e:
                logger.warning(f"Google search error for '{query}': {e}")
                continue

        # Deduplicar por marca+modelo+año
        seen = set()
        unique = []
        for v in all_results:
            key = f"{v['marca']}|{v['modelo']}|{v['año']}"
            if key not in seen:
                seen.add(key)
                unique.append(v)

        logger.info(f"Google: {len(unique)} precios únicos encontrados")
        return unique[:max_results]

    def _build_queries(self, marca: str, modelo: Optional[str], año: Optional[int], submodelo: Optional[str] = None) -> List[str]:
        """
        Construye queries optimizadas para el mercado dominicano.
        
        Formato principal: "Precio en República Dominicana [Marca] [Modelo] [Submodelo] [Año]"
        Este formato devuelve resultados directos de CarrosRD, SuperCarros, 
        MercadoLibre RD y dealers locales con precios en USD en los títulos.
        """
        # Construir la parte del vehículo
        vehiculo = marca
        if modelo:
            vehiculo += f" {modelo}"
        if submodelo:
            vehiculo += f" {submodelo}"
        if año:
            vehiculo += f" {año}"

        return [
            # Query principal — formato más efectivo para RD
            f"Precio en República Dominicana {vehiculo}",
            # Query secundaria — refuerza con USD para filtrar resultados con precio
            f"{vehiculo} precio USD República Dominicana",
            # Query terciaria — búsqueda directa en sitios conocidos
            f"{vehiculo} venta supercarros carrosrd",
        ]

    def _execute_search(self, query: str, max_results: int) -> List[Dict]:
        """Ejecuta una búsqueda en Google y extrae precios."""
        try:
            params = {
                'q': query,
                'hl': 'es',
                'gl': 'do',
                'num': min(max_results, 20),
            }

            resp = self.session.get(
                self.SEARCH_URL,
                params=params,
                timeout=10,
            )

            if resp.status_code != 200:
                logger.warning(f"Google: HTTP {resp.status_code}")
                return []

            return self._parse_search_results(resp.text, query)

        except requests.Timeout:
            logger.warning("Google: Timeout")
            return []
        except Exception as e:
            logger.error(f"Google: Error {e}")
            return []

    def _parse_search_results(self, html: str, query: str) -> List[Dict]:
        """
        Extrae precios de los resultados de Google.
        
        Los resultados de CarrosRD y SuperCarros tienen formato muy predecible:
          Título: "Honda CR-V EX-L 2019 US$35500 : República Dominicana"
          Snippet: "Precio Honda, CR-V, EX-L 2019 en República Dominicana..."
        
        También captura precios en DOP (RD$1,790,000) de SuperCarros.
        """
        soup = BeautifulSoup(html, 'html.parser')
        vehicles = []

        # Extraer marca/modelo del query original
        # Query format: "Precio en República Dominicana Honda CR-V EX-L 2019"
        query_clean = query.replace('Precio en República Dominicana ', '').replace('precio USD República Dominicana', '').strip()
        query_parts = query_clean.split()
        marca_q = query_parts[0] if query_parts else ''
        modelo_q = query_parts[1] if len(query_parts) > 1 else ''
        submodelo_q = query_parts[2] if len(query_parts) > 2 else ''

        # Extraer todo el texto visible (títulos + snippets)
        all_text = soup.get_text(separator=' ')

        # Patrón optimizado para títulos tipo CarrosRD/SuperCarros:
        # "Honda CR-V EX-L 2019 US$35500" o "USD 26,800.00"
        title_pattern = re.compile(
            r'(?:US\$|USD\s*)\s*([\d,]+(?:\.\d{2})?)',
            re.IGNORECASE
        )

        # Patrón para precios en DOP
        dop_pattern = re.compile(
            r'(?:RD\$|DOP\s*)\s*([\d,]+(?:\.\d{2})?)',
            re.IGNORECASE
        )

        # Patrón para extraer año cercano al precio
        year_pattern = re.compile(r'(20[0-2]\d)')

        seen_prices = set()

        # Extraer precios USD
        for match in title_pattern.finditer(all_text):
            try:
                price = float(match.group(1).replace(',', ''))
                if price < 3000 or price > 500000:
                    continue

                price_key = round(price, -2)  # Agrupar por centenas
                if price_key in seen_prices:
                    continue
                seen_prices.add(price_key)

                # Buscar año en contexto cercano (100 chars antes del precio)
                start = max(0, match.start() - 100)
                context = all_text[start:match.end()]
                year_match = year_pattern.search(context)
                año = int(year_match.group(1)) if year_match else 0

                vehicles.append({
                    'source': 'google',
                    'marca': marca_q,
                    'modelo': modelo_q,
                    'submodelo': submodelo_q,
                    'año': año,
                    'precio_usd': price,
                    'precio_dop': 0,
                    'moneda': 'USD',
                    'condicion': 'Referencia Web',
                    'tipo_valor': 'referencia_google',
                    'url_fuente': '',
                    'fecha_consulta': datetime.now().isoformat(),
                })
            except (ValueError, IndexError):
                continue

        # Extraer precios DOP (complementario)
        for match in dop_pattern.finditer(all_text):
            try:
                price = float(match.group(1).replace(',', ''))
                if price < 100000 or price > 30000000:
                    continue

                price_key = round(price, -3)
                if price_key in seen_prices:
                    continue
                seen_prices.add(price_key)

                start = max(0, match.start() - 100)
                context = all_text[start:match.end()]
                year_match = year_pattern.search(context)
                año = int(year_match.group(1)) if year_match else 0

                vehicles.append({
                    'source': 'google',
                    'marca': marca_q,
                    'modelo': modelo_q,
                    'submodelo': submodelo_q,
                    'año': año,
                    'precio_usd': 0,
                    'precio_dop': price,
                    'moneda': 'DOP',
                    'condicion': 'Referencia Web',
                    'tipo_valor': 'referencia_google',
                    'url_fuente': '',
                    'fecha_consulta': datetime.now().isoformat(),
                })
            except (ValueError, IndexError):
                continue

        return vehicles


google_vehicle_search = GoogleVehicleSearch()
