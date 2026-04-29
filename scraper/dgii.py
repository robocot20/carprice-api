"""
Scraper para la DGII (Dirección General de Impuestos Internos)
Portal: https://dgii.gov.do/vehiculosMotor/consultas/Paginas/default.aspx

URLs REALES de formularios (verificadas 27 abril 2026):
  - Livianos:  https://dgii.gov.do/app/WebApps/ConsultasWeb2/ConsultasWeb/consultas/vehiculosLivianos.aspx
  - Pesados:   https://dgii.gov.do/app/WebApps/ConsultasWeb2/ConsultasWeb/consultas/vehiculosPesados.aspx
  - Camiones:  https://dgii.gov.do/app/WebApps/ConsultasWeb2/ConsultasWeb/consultas/camionesAutobuses.aspx

Controles ASP.NET del formulario de livianos (descubiertos por inspección):
  - Marca:     ctl00$cphMain$ddlMarca (dropdown con ~250 marcas)
  - Modelo:    ctl00$cphMain$ddlModelo (se carga al seleccionar marca)
  - Categoría: ctl00$cphMain$ddlCategoria
  - Año:       ctl00$cphMain$ddlAnio
  - Tabla:     ctl00$cphMain$dgVehiculosLivianos (DataGrid con Marca|Modelo|Tipo|Año|Valor)

Los valores están en DOP (pesos dominicanos).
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

    PORTAL_URL = "https://dgii.gov.do/vehiculosMotor/consultas/Paginas/default.aspx"

    # URLs REALES verificadas (ConsultasWeb2, NO ConsultasWeb)
    ENDPOINTS = {
        'livianos': {
            'url': "https://dgii.gov.do/app/WebApps/ConsultasWeb2/ConsultasWeb/consultas/vehiculosLivianos.aspx",
            'grid_id': 'ctl00$cphMain$dgVehiculosLivianos',
            'label': 'Vehículos Livianos',
        },
        'pesados': {
            'url': "https://dgii.gov.do/app/WebApps/ConsultasWeb2/ConsultasWeb/consultas/vehiculosPesados.aspx",
            'grid_id': 'ctl00$cphMain$dgVehiculosPesados',
            'label': 'Vehículos Pesados',
        },
        'camiones': {
            'url': "https://dgii.gov.do/app/WebApps/ConsultasWeb2/ConsultasWeb/consultas/camionesAutobuses.aspx",
            'grid_id': 'ctl00$cphMain$dgCamionesAutobuses',
            'label': 'Camiones y Autobuses',
        },
    }

    # Nombres de controles ASP.NET del formulario
    CONTROLS = {
        'marca': 'ctl00$cphMain$ddlMarca',
        'modelo': 'ctl00$cphMain$ddlModelo',
        'categoria': 'ctl00$cphMain$ddlCategoria',
        'año': 'ctl00$cphMain$ddlAnio',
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
        Consulta valores en la DGII.

        Args:
            marca: Marca (debe coincidir con nombre DGII, ej: "HONDA", "TOYOTA")
            modelo: Modelo
            año: Año del vehículo
            max_results: Máximo de resultados
            categorias: ['livianos', 'pesados', 'camiones']
        """
        if categorias is None:
            categorias = ['livianos', 'pesados', 'camiones']

        all_vehicles = []

        for cat in categorias:
            if cat not in self.ENDPOINTS:
                continue

            endpoint = self.ENDPOINTS[cat]
            logger.info(f"DGII [{endpoint['label']}]: marca={marca}, modelo={modelo}, año={año}")

            try:
                vehicles = self._query_endpoint(
                    endpoint['url'], marca, modelo, año,
                    max_results - len(all_vehicles),
                )
                for v in vehicles:
                    v['categoria_dgii'] = endpoint['label']
                all_vehicles.extend(vehicles)

                if len(all_vehicles) >= max_results:
                    break
            except Exception as e:
                logger.warning(f"DGII [{endpoint['label']}]: Error - {e}")
                continue

        logger.info(f"DGII total: {len(all_vehicles)} vehículos")
        return all_vehicles[:max_results]

    def _query_endpoint(
        self, url: str, marca: Optional[str],
        modelo: Optional[str], año: Optional[int],
        max_results: int,
    ) -> List[Dict]:
        """Consulta un endpoint específico de la DGII."""

        # Paso 1: GET para obtener ViewState y opciones de dropdowns
        try:
            resp = self.session.get(url, timeout=15)
            if resp.status_code != 200:
                logger.warning(f"DGII GET: HTTP {resp.status_code}")
                return []
        except requests.Timeout:
            logger.warning("DGII: Timeout en GET")
            return []

        soup = BeautifulSoup(resp.text, 'html.parser')

        # Extraer campos ASP.NET
        viewstate = self._get_hidden(soup, '__VIEWSTATE')
        viewstate_gen = self._get_hidden(soup, '__VIEWSTATEGENERATOR')
        event_validation = self._get_hidden(soup, '__EVENTVALIDATION')

        if not viewstate:
            # Si no hay ViewState, intentar parsear la página directamente
            return self._parse_table(resp.text, marca, modelo, año, max_results)

        # Paso 2: Encontrar el valor de la marca en el dropdown
        marca_value = self._find_option_value(soup, self.CONTROLS['marca'], marca)
        if not marca_value and marca:
            # Intentar con el nombre en mayúsculas (la DGII usa MAYÚSCULAS)
            marca_value = self._find_option_value(soup, self.CONTROLS['marca'], marca.upper())

        # Paso 3: POST con la marca seleccionada
        data = {
            '__VIEWSTATE': viewstate,
            '__VIEWSTATEGENERATOR': viewstate_gen,
            '__EVENTVALIDATION': event_validation,
            '__EVENTTARGET': self.CONTROLS['marca'],
            '__EVENTARGUMENT': '',
            self.CONTROLS['marca']: marca_value or '',
        }

        if año:
            data[self.CONTROLS['año']] = str(año)

        try:
            resp2 = self.session.post(url, data=data, timeout=15)
            if resp2.status_code != 200:
                return []
        except requests.Timeout:
            logger.warning("DGII: Timeout en POST marca")
            return []

        # Si hay modelo, hacer segundo POST
        if modelo:
            soup2 = BeautifulSoup(resp2.text, 'html.parser')
            viewstate2 = self._get_hidden(soup2, '__VIEWSTATE')
            event_validation2 = self._get_hidden(soup2, '__EVENTVALIDATION')
            modelo_value = self._find_option_value(soup2, self.CONTROLS['modelo'], modelo)

            if modelo_value and viewstate2:
                data2 = {
                    '__VIEWSTATE': viewstate2,
                    '__VIEWSTATEGENERATOR': self._get_hidden(soup2, '__VIEWSTATEGENERATOR'),
                    '__EVENTVALIDATION': event_validation2,
                    '__EVENTTARGET': self.CONTROLS['modelo'],
                    '__EVENTARGUMENT': '',
                    self.CONTROLS['marca']: marca_value or '',
                    self.CONTROLS['modelo']: modelo_value,
                }
                if año:
                    data2[self.CONTROLS['año']] = str(año)

                try:
                    resp2 = self.session.post(url, data=data2, timeout=15)
                except requests.Timeout:
                    logger.warning("DGII: Timeout en POST modelo")

        return self._parse_table(resp2.text, marca, modelo, año, max_results)

    def _parse_table(
        self, html: str, marca: Optional[str],
        modelo: Optional[str], año: Optional[int],
        max_results: int,
    ) -> List[Dict]:
        """Parsea la tabla DataGrid de la DGII."""
        soup = BeautifulSoup(html, 'html.parser')
        vehicles = []

        # Buscar la tabla de resultados (DataGrid ASP.NET)
        tables = soup.find_all('table')
        for table in tables:
            rows = table.find_all('tr')
            if len(rows) < 2:
                continue

            # Verificar si es la tabla de vehículos (tiene columnas Marca|Modelo|Tipo|Año|Valor)
            header = rows[0]
            header_text = header.get_text().lower()
            if 'marca' not in header_text and 'modelo' not in header_text:
                continue

            for row in rows[1:]:
                cells = row.find_all('td')
                if len(cells) < 5:
                    continue

                texts = [c.get_text(strip=True) for c in cells]

                try:
                    v_marca = texts[0].strip()
                    v_modelo = texts[1].strip()
                    v_tipo = texts[2].strip() if len(texts) > 2 else ''
                    v_año_text = texts[3].strip() if len(texts) > 3 else ''
                    v_valor_text = texts[4].strip() if len(texts) > 4 else ''

                    # Parsear año
                    año_match = re.search(r'(\d{4})', v_año_text)
                    v_año = int(año_match.group(1)) if año_match else 0

                    # Parsear valor (formato: RD$1,518,577.29)
                    valor_clean = re.sub(r'[RD$\s]', '', v_valor_text).replace(',', '')
                    v_valor = float(valor_clean) if valor_clean else 0

                    if v_valor <= 0 or not v_marca:
                        continue

                    # Filtrar por marca/modelo/año si se especificaron
                    if marca and marca.upper() not in v_marca.upper():
                        continue
                    if modelo and modelo.upper() not in v_modelo.upper():
                        continue
                    if año and v_año != año:
                        continue

                    vehicles.append({
                        'source': 'dgii',
                        'marca': v_marca,
                        'modelo': v_modelo,
                        'submodelo': '',
                        'año': v_año,
                        'precio_dop': v_valor,
                        'precio_usd': 0,
                        'moneda': 'DOP',
                        'condicion': 'Referencia DGII',
                        'tipo_valor': 'tasacion_fiscal',
                        'tipo_vehiculo': v_tipo,
                        'fecha_consulta': datetime.now().isoformat(),
                    })

                    if len(vehicles) >= max_results:
                        return vehicles

                except (ValueError, IndexError) as e:
                    continue

        return vehicles

    def _get_hidden(self, soup: BeautifulSoup, name: str) -> str:
        """Extrae campo hidden de formulario ASP.NET."""
        field = soup.find('input', {'name': name})
        return field.get('value', '') if field else ''

    def _find_option_value(self, soup: BeautifulSoup, control_name: str, search_text: Optional[str]) -> Optional[str]:
        """Busca el valor de una opción en un dropdown ASP.NET."""
        if not search_text:
            return None

        select = soup.find('select', {'name': control_name})
        if not select:
            return None

        search_upper = search_text.upper().strip()

        for option in select.find_all('option'):
            option_text = option.get_text(strip=True).upper()
            if option_text == search_upper or search_upper in option_text:
                return option.get('value', '')

        return None


dgii_scraper = DGIIScraper()
