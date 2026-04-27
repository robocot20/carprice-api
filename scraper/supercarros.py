"""
Scraper para SuperCarros.com
Extrae informacion de vehiculos en venta en Republica Dominicana.
"""

import requests
import logging
import re
import time
from datetime import datetime
from typing import List, Dict, Optional
from urllib.parse import urljoin, urlencode
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


class SuperCarrosScraper:
    """Scraper para el sitio SuperCarros.com"""
    
    BASE_URL = "https://www.supercarros.com"
    SEARCH_URL = f"{BASE_URL}/1/"
    
    # Headers para simular un navegador real
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'es-DO,es;q=0.9,en-US;q=0.8,en;q=0.7',
        'Accept-Encoding': 'gzip, deflate, br',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Cache-Control': 'max-age=0',
    }
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        self.vehicles_scraped = 0
    
    def search_vehicles(
        self,
        marca: Optional[str] = None,
        modelo: Optional[str] = None,
        año_desde: Optional[int] = None,
        año_hasta: Optional[int] = None,
        precio_desde: Optional[int] = None,
        precio_hasta: Optional[int] = None,
        max_results: int = 100
    ) -> List[Dict]:
        """
        Busca vehiculos en SuperCarros.com
        
        Args:
            marca: Marca del vehiculo
            modelo: Modelo del vehiculo
            año_desde: Año minimo
            año_hasta: Año maximo
            precio_desde: Precio minimo en USD
            precio_hasta: Precio maximo en USD
            max_results: Maximo numero de resultados
            
        Returns:
            Lista de diccionarios con informacion de vehiculos
        """
        vehicles = []
        page = 1
        
        while len(vehicles) < max_results:
            try:
                page_vehicles = self._get_page(
                    page=page,
                    marca=marca,
                    modelo=modelo,
                    año_desde=año_desde,
                    año_hasta=año_hasta,
                    precio_desde=precio_desde,
                    precio_hasta=precio_hasta
                )
                
                if not page_vehicles:
                    break
                
                vehicles.extend(page_vehicles)
                logger.info(f"Pagina {page}: {len(page_vehicles)} vehiculos encontrados")
                
                # Verificar si llegamos al limite
                if len(page_vehicles) < 20:  # Ultima pagina
                    break
                
                page += 1
                time.sleep(1.5)  # Respetar el servidor
                
            except Exception as e:
                logger.error(f"Error en pagina {page}: {e}")
                break
        
        self.vehicles_scraped = len(vehicles)
        logger.info(f"Total vehiculos scrapeados de SuperCarros: {len(vehicles)}")
        return vehicles[:max_results]
    
    def _get_page(
        self,
        page: int = 1,
        marca: Optional[str] = None,
        modelo: Optional[str] = None,
        año_desde: Optional[int] = None,
        año_hasta: Optional[int] = None,
        precio_desde: Optional[int] = None,
        precio_hasta: Optional[int] = None
    ) -> List[Dict]:
        """Obtiene una pagina de resultados"""
        
        # Construir URL con parametros
        params = {}
        if marca:
            params['Brands'] = marca
        if modelo:
            params['Models'] = modelo
        if año_desde:
            params['YearFrom'] = año_desde
        if año_hasta:
            params['YearTo'] = año_hasta
        if precio_desde:
            params['PriceFrom'] = precio_desde
        if precio_hasta:
            params['PriceTo'] = precio_hasta
        
        url = f"{self.SEARCH_URL}{page}/"
        if params:
            url = f"{url}?{urlencode(params)}"
        
        logger.debug(f"Consultando: {url}")
        
        response = self.session.get(url, timeout=30)
        response.raise_for_status()
        
        return self._parse_listing_page(response.text)
    
    def _parse_listing_page(self, html: str) -> List[Dict]:
        """Parsea la pagina de listado de vehiculos"""
        soup = BeautifulSoup(html, 'html.parser')
        vehicles = []
        
        # Buscar items de vehiculos - probamos multiples selectores
        selectors = [
            '.vehicle-item',
            '.listing-item',
            '.car-item',
            '[data-vehicle]',
            '.search-results .item',
            '.result-item',
        ]
        
        vehicle_elements = []
        for selector in selectors:
            vehicle_elements = soup.select(selector)
            if vehicle_elements:
                break
        
        # Si no encontramos con selectores especificos, buscar estructuras comunes
        if not vehicle_elements:
            # Buscar divs que contengan precios y marcas
            for div in soup.find_all('div', class_=lambda x: x and any(
                term in x.lower() for term in ['vehicle', 'car', 'listing', 'result', 'item']
            )):
                if div.find(string=re.compile(r'US\$|USD|\$')):
                    vehicle_elements.append(div)
        
        for element in vehicle_elements:
            try:
                vehicle = self._parse_vehicle_element(element)
                if vehicle and vehicle.get('precio_usd', 0) > 0:
                    vehicles.append(vehicle)
            except Exception as e:
                logger.debug(f"Error parseando vehiculo: {e}")
                continue
        
        return vehicles
    
    def _parse_vehicle_element(self, element) -> Optional[Dict]:
        """Parsea un elemento individual de vehiculo"""
        vehicle = {
            'source': 'supercarros',
            'fecha_extraccion': datetime.now().isoformat(),
        }
        
        # Extraer precio
        price_selectors = [
            '.price',
            '.vehicle-price',
            '[class*="price"]',
            '.cost',
            'span:contains("US$")',
        ]
        
        price_text = self._extract_text(element, price_selectors)
        if price_text:
            vehicle['precio_usd'] = self._parse_price(price_text)
            vehicle['precio_original'] = vehicle['precio_usd']
            vehicle['moneda_original'] = 'USD'
        
        # Extraer titulo (marca + modelo)
        title_selectors = [
            'h2',
            'h3',
            '.title',
            '.vehicle-title',
            '.name',
            'a[title]',
        ]
        
        title = self._extract_text(element, title_selectors)
        if title:
            marca, modelo, submodelo = self._parse_title(title)
            vehicle['marca'] = marca
            vehicle['modelo'] = modelo
            vehicle['submodelo'] = submodelo
        
        # Extraer año
        year_selectors = [
            '.year',
            '[class*="year"]',
            '.año',
        ]
        
        year_text = self._extract_text(element, year_selectors)
        if year_text:
            vehicle['año'] = self._parse_year(year_text)
        elif title:
            # Intentar extraer año del titulo
            year_match = re.search(r'\b(19|20)\d{2}\b', title)
            if year_match:
                vehicle['año'] = int(year_match.group())
        
        # Extraer kilometraje
        mileage_selectors = [
            '.mileage',
            '.km',
            '[class*="mileage"]',
            '.kilometraje',
        ]
        
        mileage_text = self._extract_text(element, mileage_selectors)
        if mileage_text:
            vehicle['kilometraje'] = self._parse_mileage(mileage_text)
        
        # Extraer imagen
        img = element.find('img')
        if img:
            vehicle['imagen_url'] = img.get('src') or img.get('data-src') or img.get('data-original')
        
        # Extraer URL del detalle
        link = element.find('a', href=True)
        if link:
            vehicle['url_detalle'] = urljoin(self.BASE_URL, link['href'])
        
        # Extraer ubicacion
        location_selectors = [
            '.location',
            '.place',
            '[class*="location"]',
            '.ciudad',
        ]
        
        location = self._extract_text(element, location_selectors)
        if location:
            vehicle['ubicacion'] = location
        
        # Extraer condicion (Nuevo/Usado)
        condition_selectors = [
            '.condition',
            '.estado',
            '[class*="condition"]',
        ]
        
        condition = self._extract_text(element, condition_selectors)
        if condition:
            vehicle['condicion'] = 'Nuevo' if 'nuevo' in condition.lower() else 'Usado'
        else:
            vehicle['condicion'] = 'Usado'  # Por defecto en RD
        
        # Validar datos minimos
        if not vehicle.get('marca') or not vehicle.get('precio_usd'):
            return None
        
        if not vehicle.get('año'):
            vehicle['año'] = datetime.now().year  # Fallback
        
        return vehicle
    
    @staticmethod
    def _extract_text(element, selectors: List[str]) -> Optional[str]:
        """Extrae texto de un elemento probando multiples selectores"""
        for selector in selectors:
            try:
                found = element.select_one(selector)
                if found:
                    return found.get_text(strip=True)
            except Exception:
                continue
        return None
    
    @staticmethod
    def _parse_price(price_text: str) -> float:
        """Parsea un precio de texto a numero"""
        # Limpiar el texto
        cleaned = price_text.replace('US$', '').replace('USD', '').replace('$', '')
        cleaned = cleaned.replace(',', '').replace(' ', '')
        
        # Extraer numeros
        match = re.search(r'[\d.]+', cleaned)
        if match:
            try:
                return float(match.group())
            except ValueError:
                pass
        return 0.0
    
    @staticmethod
    def _parse_title(title: str) -> tuple:
        """Parsea el titulo para extraer marca, modelo y submodelo"""
        parts = title.split()
        
        if len(parts) >= 2:
            marca = parts[0]
            # El modelo puede ser una o dos palabras
            if len(parts) >= 3 and parts[2] and not parts[2].isdigit():
                modelo = f"{parts[1]} {parts[2]}"
                submodelo = ' '.join(parts[3:]) if len(parts) > 3 else ''
            else:
                modelo = parts[1]
                submodelo = ' '.join(parts[2:]) if len(parts) > 2 else ''
        else:
            marca = title
            modelo = ''
            submodelo = ''
        
        return marca, modelo, submodelo
    
    @staticmethod
    def _parse_year(year_text: str) -> int:
        """Extrae el año de un texto"""
        match = re.search(r'\b(19|20)\d{2}\b', year_text)
        if match:
            year = int(match.group())
            if 1950 <= year <= datetime.now().year + 1:
                return year
        return datetime.now().year
    
    @staticmethod
    def _parse_mileage(mileage_text: str) -> int:
        """Parsea el kilometraje"""
        cleaned = mileage_text.lower().replace('km', '').replace('miles', '').replace(',', '').replace(' ', '')
        match = re.search(r'\d+', cleaned)
        if match:
            try:
                return int(match.group())
            except ValueError:
                pass
        return 0
    
    def get_vehicle_detail(self, url: str) -> Optional[Dict]:
        """
        Obtiene el detalle completo de un vehiculo.
        
        Args:
            url: URL de la pagina de detalle del vehiculo
            
        Returns:
            Dict con informacion detallada o None
        """
        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Extraer informacion adicional del detalle
            detail = {
                'url_detalle': url,
                'source': 'supercarros',
            }
            
            # Descripcion
            desc_selectors = [
                '.description',
                '.vehicle-description',
                '[class*="description"]',
            ]
            
            for selector in desc_selectors:
                desc = soup.select_one(selector)
                if desc:
                    detail['descripcion'] = desc.get_text(strip=True)
                    break
            
            # Telefono del vendedor
            phone_selectors = [
                '.phone',
                '.telefono',
                'a[href^="tel:"]',
            ]
            
            for selector in phone_selectors:
                phone = soup.select_one(selector)
                if phone:
                    detail['telefono'] = phone.get_text(strip=True) or phone.get('href', '').replace('tel:', '')
                    break
            
            # Vendedor
            seller_selectors = [
                '.seller',
                '.vendedor',
                '.dealer-name',
            ]
            
            for selector in seller_selectors:
                seller = soup.select_one(selector)
                if seller:
                    detail['vendedor'] = seller.get_text(strip=True)
                    break
            
            return detail
            
        except Exception as e:
            logger.error(f"Error obteniendo detalle de {url}: {e}")
            return None
    
    def save_to_db(self, vehicles: List[Dict]):
        """PRO-002: Persiste vehiculos scrapeados en la base de datos."""
        from models.database import SessionLocal
        from models.vehicle import Vehicle as VehicleModel
        
        db = SessionLocal()
        try:
            for v in vehicles:
                vehicle = VehicleModel(
                    source=v.get('source', 'supercarros'),
                    external_id=v.get('external_id'),
                    marca=v.get('marca', ''),
                    modelo=v.get('modelo', ''),
                    submodelo=v.get('submodelo', ''),
                    año=v.get('año', datetime.now().year),
                    precio_usd=v.get('precio_usd', 0),
                    precio_original=v.get('precio_original'),
                    moneda_original=v.get('moneda_original', 'USD'),
                    condicion=v.get('condicion', 'Usado'),
                    kilometraje=v.get('kilometraje'),
                    transmision=v.get('transmision'),
                    combustible=v.get('combustible'),
                    color=v.get('color'),
                    ubicacion=v.get('ubicacion'),
                    vendedor=v.get('vendedor'),
                    telefono=v.get('telefono'),
                    imagen_url=v.get('imagen_url'),
                    url_detalle=v.get('url_detalle'),
                    fecha_publicacion=datetime.now(),
                    activo=True,
                )
                db.add(vehicle)
            db.commit()
            logger.info(f"Guardados {len(vehicles)} vehiculos de SuperCarros en BD")
        except Exception as e:
            logger.error(f"Error guardando vehiculos en BD: {e}")
            db.rollback()
        finally:
            db.close()


# Instancia global
supercarros_scraper = SuperCarrosScraper()
