"""
Scraper para la DGII (Dirección General de Impuestos Internos)
Portal: https://dgii.gov.do/vehiculosMotor/consultas/Paginas/default.aspx

Consulta valores de vehículos en TRES categorías:
  1. Vehículos Livianos  → ConsultaAutos2.aspx
  2. Vehículos Pesados   → valoresVehiculosPesados (iframe interno)
  3. Camiones/Autobuses  → valoresCamionesAutobuses (iframe interno)

Los valores de la DGII son tasaciones fiscales oficiales en DOP.
"""

import requests
import logging
import re
from datetime import datetime
from typing import List, Dict, Optional
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


class DGIIScraper:
    """Scraper para valores de vehículos de la DGII — todas las categorías."""

    # Portal principal
    PORTAL_URL = "https://dgii.gov.do/vehiculosMotor/consultas/Paginas/default.aspx"

    # URLs de consulta por categoría (formularios internos de la DGII)
    ENDPOINTS = {
        'livianos': {
            'page': "https://dgii.gov.do/vehiculosMotor/consultas/Paginas/valoresVehiculosLivianos.aspx",
            'form': "https://dgii.gov.do/app/WebApps/Consultas/valoresVehiculosLivianos/ConsultaAutos2.aspx",
            'label': 'Vehículos Livianos',
        },
        'pesados': {
            'page': "https://dgii.gov.do/vehiculosMotor/consultas/Paginas/valoresVehiculosPesados.aspx",
            'form': "https://dgii.gov.do/app/WebApps/Consultas/valoresVehiculosPesados/ConsultaPesados.aspx",
            'label': 'Vehículos Pesados',
        },
        'camiones': {
            'page': "https://dgii.gov.do/vehiculosMotor/consultas/Paginas/valoresCamionesAutobuses.aspx",
            'form': "https://dgii.gov.do/app/WebApps/Consultas/valoresCamionesAutobuses/ConsultaCamiones.aspx",
            'label': 'Camiones y Autobuses',
        },
        'fidedignos': {
            'page': "https://dgii.gov.do/vehiculosMotor/consultas/Paginas/Valores-Fidedignos.aspx",
            'form': "https://dgii.gov.do/app/WebApps/Consultas/valoresVehiculosLivianos/ConsultaAutos2.aspx",
            'label': 'Valores Fidedignos',
        },
    }

    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,*/*',
        'Accept-Language': 'es-DO,es;q=0.9',
    }

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def search_vehicles(
        self,
        marca: Optional[str] = None,
        modelo: Optional[str] = None,
        año: Optional[int] = None,
        max_results: int = 50,
        categorias: Optional[List[str]] = None,
    ) -> List[Dict]:
        """
        Consulta valores en todas las categorías de la DGII.
        
        Args:
            marca: Marca del vehículo
            modelo: Modelo del vehículo
            año: Año del vehículo
            max_results: Máximo de resultados totales
            categorias: Lista de categorías a consultar.
                        Default: ['livianos', 'pesados', 'camiones']
        
        Returns:
            Lista de vehículos con valores fiscales
        """
        if categorias is None:
            categorias = ['livianos', 'pesados', 'camiones']

        all_vehicles = []

        for cat in categorias:
            if cat not in self.ENDPOINTS:
                continue

            endpoint = self.ENDPOINTS[cat]
            logger.info(f"DGII [{endpoint['label']}]: Consultando marca={marca}, modelo={modelo}, año={año}")

            try:
                vehicles = self._query_category(
                    endpoint, marca, modelo, año,
                    max_results=max_results - len(all_vehicles),
                )
                # Etiquetar la categoría
                for v in vehicles:
                    v['categoria_dgii'] = endpoint['label']

                all_vehicles.extend(vehicles)

                if len(all_vehicles) >= max_results:
                    break

            except Exception as e:
                logger.warning(f"DGII [{endpoint['label']}]: Error - {e}")
                continue

        logger.info(f"DGII total: {len(all_vehicles)} vehículos de {len(categorias)} categoría(s)")
        return all_vehicles[:max_results]

    def _query_category(
        self, endpoint: Dict, marca: Optional[str],
        modelo: Optional[str], año: Optional[int],
        max_results: int = 30,
    ) -> List[Dict]:
        """Consulta una categoría específica de la DGII."""
        vehicles = []

        # Estrategia 1: Intentar el formulario directo
        try:
            vehicles = self._query_form(endpoint['form'], marca, modelo, año, max_results)
            if vehicles:
                return vehicles
        except Exception as e:
            logger.debug(f"DGII form fallback: {e}")

        # Estrategia 2: Intentar la página contenedora (puede tener iframe con src)
        try:
            vehicles = self._query_page(endpoint['page'], marca, modelo, año, max_results)
            if vehicles:
                return vehicles
        except Exception as e:
            logger.debug(f"DGII page fallback: {e}")

        return vehicles

    def _query_form(
        self, form_url: str, marca: Optional[str],
        modelo: Optional[str], año: Optional[int],
        max_results: int,
    ) -> List[Dict]:
        """Consulta un formulario ASP.NET de la DGII."""
        # Paso 1: GET para obtener ViewState
        resp = self.session.get(form_url, timeout=15)
        if resp.status_code != 200:
            return []

        soup = BeautifulSoup(resp.text, 'html.parser')
        viewstate = self._get_aspnet_field(soup, '__VIEWSTATE')
        if not viewstate:
            # Intentar parsear la página directamente si tiene datos
            return self._extract_from_html(resp.text, marca, modelo, año, max_results)

        # Paso 2: POST con filtros
        data = {
            '__VIEWSTATE': viewstate,
            '__VIEWSTATEGENERATOR': self._get_aspnet_field(soup, '__VIEWSTATEGENERATOR'),
            '__EVENTVALIDATION': self._get_aspnet_field(soup, '__EVENTVALIDATION'),
        }

        # Detectar controles del formulario
        for control in soup.find_all(['select', 'input']):
            name = control.get('name', '').lower()
            ctrl_name = control.get('name', '')
            if not ctrl_name:
                continue

            if marca and ('marca' in name or 'brand' in name or 'make' in name):
                data[ctrl_name] = marca
            elif modelo and ('modelo' in name or 'model' in name):
                data[ctrl_name] = modelo
            elif año and ('año' in name or 'ano' in name or 'year' in name):
                data[ctrl_name] = str(año)
            elif 'buscar' in name or 'search' in name or 'btn' in name:
                data[ctrl_name] = control.get('value', 'Buscar')

        resp2 = self.session.post(form_url, data=data, timeout=15)
        if resp2.status_code != 200:
            return []

        return self._extract_from_html(resp2.text, marca, modelo, año, max_results)

    def _query_page(
        self, page_url: str, marca: Optional[str],
        modelo: Optional[str], año: Optional[int],
        max_results: int,
    ) -> List[Dict]:
        """Consulta la página contenedora que puede tener un iframe."""
        resp = self.session.get(page_url, timeout=15)
        if resp.status_code != 200:
            return []

        soup = BeautifulSoup(resp.text, 'html.parser')

        # Buscar iframe con la URL del formulario real
        iframes = soup.find_all('iframe')
        for iframe in iframes:
            src = iframe.get('src', '')
            if src and 'Consulta' in src:
                # Intentar con la URL del iframe
                if not src.startswith('http'):
                    src = 'https://dgii.gov.do' + src
                return self._query_form(src, marca, modelo, año, max_results)

        # Sin iframe, intentar parsear la página directamente
        return self._extract_from_html(resp.text, marca, modelo, año, max_results)

    def _extract_from_html(
        self, html: str, marca: Optional[str],
        modelo: Optional[str], año: Optional[int],
        max_results: int,
    ) -> List[Dict]:
        """Extrae datos de vehículos de cualquier HTML de la DGII."""
        soup = BeautifulSoup(html, 'html.parser')
        vehicles = []

        # Estrategia A: Tablas con datos tabulares
        for table in soup.find_all('table'):
            rows = table.find_all('tr')
            if len(rows) < 2:
                continue

            for row in rows[1:]:  # Skip header
                cells = row.find_all('td')
                if len(cells) >= 3:
                    vehicle = self._parse_table_row(cells)
                    if vehicle and self._matches_filter(vehicle, marca, modelo, año):
                        vehicles.append(vehicle)
                        if len(vehicles) >= max_results:
                            return vehicles

        # Estrategia B: GridView ASP.NET (clases como GridView, DataGrid)
        if not vehicles:
            grids = soup.find_all(['div', 'table'], class_=re.compile(r'grid|Grid|data|Data', re.I))
            for grid in grids:
                rows = grid.find_all('tr')
                for row in rows[1:]:
                    cells = row.find_all('td')
                    if len(cells) >= 3:
                        vehicle = self._parse_table_row(cells)
                        if vehicle and self._matches_filter(vehicle, marca, modelo, año):
                            vehicles.append(vehicle)
                            if len(vehicles) >= max_results:
                                return vehicles

        # Estrategia C: Texto libre con patrones de precio
        if not vehicles:
            vehicles = self._extract_from_text(soup.get_text(), marca, modelo, año, max_results)

        return vehicles

    def _parse_table_row(self, cells) -> Optional[Dict]:
        """Parsea una fila de tabla de la DGII."""
        try:
            texts = [c.get_text(strip=True) for c in cells]
            texts = [t for t in texts if t]  # Remove empty

            if len(texts) < 3:
                return None

            # Intentar detectar los campos por posición y contenido
            marca_text = ''
            modelo_text = ''
            año_val = 0
            valor = 0

            for i, t in enumerate(texts):
                # Detectar año (4 dígitos entre 1990 y 2030)
                año_match = re.search(r'\b(19[9]\d|20[0-2]\d)\b', t)
                if año_match and not año_val:
                    año_val = int(año_match.group(1))
                    continue

                # Detectar valor monetario
                valor_match = re.search(r'[\$RD]*\s*([\d,]+(?:\.\d{2})?)', t)
                if valor_match and not valor:
                    try:
                        v = float(valor_match.group(1).replace(',', ''))
                        if v > 1000:  # Valor razonable
                            valor = v
                            continue
                    except ValueError:
                        pass

                # El resto son marca/modelo
                if not marca_text:
                    marca_text = t
                elif not modelo_text:
                    modelo_text = t

            if not marca_text or valor <= 0:
                return None

            return {
                'source': 'dgii',
                'marca': marca_text.strip()[:100],
                'modelo': modelo_text.strip()[:100],
                'submodelo': texts[4].strip()[:100] if len(texts) > 4 else '',
                'año': año_val,
                'precio_dop': valor,
                'precio_usd': 0,
                'moneda': 'DOP',
                'condicion': 'Referencia DGII',
                'tipo_valor': 'tasacion_fiscal',
                'fecha_consulta': datetime.now().isoformat(),
            }
        except Exception:
            return None

    def _extract_from_text(
        self, text: str, marca: Optional[str],
        modelo: Optional[str], año: Optional[int],
        max_results: int,
    ) -> List[Dict]:
        """Extrae precios de texto libre."""
        vehicles = []

        # Marcas comunes para detectar en texto
        marcas_conocidas = (
            'Toyota|Honda|Hyundai|Kia|Nissan|Ford|Chevrolet|Jeep|BMW|Mercedes|'
            'Mazda|Mitsubishi|Dodge|Lexus|Audi|Volkswagen|Suzuki|BYD|Chery|'
            'Geely|Isuzu|Peugeot|Renault|Volvo|Subaru|Ram|GMC|Cadillac|'
            'Lincoln|Chrysler|Fiat|Porsche|Land Rover|Jaguar|Tesla|Mini|'
            'Infiniti|Acura|Genesis|MG|Changan|Great Wall|Haval|Jetour|JAC'
        )

        pattern = re.compile(
            rf'({marcas_conocidas})\s+([\w\s\-]+?)\s+(\d{{4}})\s+.*?'
            rf'(?:RD\$|DOP|US\$|USD)?\s*([\d,]+(?:\.\d{{2}})?)',
            re.IGNORECASE
        )

        for m in pattern.finditer(text):
            try:
                v_marca = m.group(1).strip()
                v_modelo = m.group(2).strip()[:50]
                v_año = int(m.group(3))
                v_valor = float(m.group(4).replace(',', ''))

                if v_valor < 1000 or v_año < 1990:
                    continue

                vehicle = {
                    'source': 'dgii',
                    'marca': v_marca,
                    'modelo': v_modelo,
                    'submodelo': '',
                    'año': v_año,
                    'precio_dop': v_valor if v_valor > 50000 else 0,
                    'precio_usd': v_valor if v_valor <= 50000 else 0,
                    'moneda': 'DOP' if v_valor > 50000 else 'USD',
                    'condicion': 'Referencia DGII',
                    'tipo_valor': 'tasacion_fiscal',
                    'fecha_consulta': datetime.now().isoformat(),
                }

                if self._matches_filter(vehicle, marca, modelo, año):
                    vehicles.append(vehicle)
                    if len(vehicles) >= max_results:
                        break
            except (ValueError, IndexError):
                continue

        return vehicles

    def _matches_filter(
        self, vehicle: Dict, marca: Optional[str],
        modelo: Optional[str], año: Optional[int],
    ) -> bool:
        """Verifica si un vehículo coincide con los filtros."""
        if marca and marca.lower() not in vehicle.get('marca', '').lower():
            return False
        if modelo and modelo.lower() not in vehicle.get('modelo', '').lower():
            return False
        if año and vehicle.get('año') and vehicle['año'] != año:
            return False
        return True

    def _get_aspnet_field(self, soup: BeautifulSoup, name: str) -> str:
        """Extrae un campo hidden de un formulario ASP.NET."""
        field = soup.find('input', {'name': name})
        return field.get('value', '') if field else ''


# Instancia global
dgii_scraper = DGIIScraper()
