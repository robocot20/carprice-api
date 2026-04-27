"""
Scraper para CarrosRD.com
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


class CarrosRDScraper:
    """Scraper para el sitio CarrosRD.com"""
    
    BASE_URL = "https://carrosrd.com"
    SEARCH_URL = f"{BASE_URL}/carros"
    API_URL = f"{BASE_URL}/api/buscar"
    
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'es-DO,es;q=0.9,en-US;q=0.8,en;q=0.7',
        'Accept-Encoding': 'gzip, deflate, br',
        'DNT': '1',
        'Connection': 'keep-alive',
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
        Busca vehiculos en CarrosRD.com
        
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
                logger.info(f"Pagina {page}: {len(page_vehicles)} vehiculos encontrados en CarrosRD")
                
                if len(page_vehicles) < 20:
                    break
                
                page += 1
                time.sleep(1.5)
                
            except Exception as e:
                logger.error(f"Error en pagina {page} de CarrosRD: {e}")
                break
        
        self.vehicles_scraped = len(vehicles)
        logger.info(f"Total vehiculos scrapeados de CarrosRD: {len(vehicles)}")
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
        """Obtiene una pagina de resultados de CarrosRD"""
        
        params = {'page': page}
        
        if marca:
            params['marca'] = marca
        if modelo:
            params['modelo'] = modelo
        if año_desde:
            params['ano_desde'] = año_desde
        if año_hasta:
            params['ano_hasta'] = año_hasta
        if precio_desde:
            params['precio_desde'] = precio_desde
        if precio_hasta:
            params['precio_hasta'] = precio_hasta
        
        url = self.SEARCH_URL
        if params:
            url = f"{url}?{urlencode(params)}"
        
        logger.debug(f"Consultando CarrosRD: {url}")
        
        response = self.session.get(url, timeout=30)
        response.raise_for_status()
        
        return self._parse_listing_page(response.text)
    
    def _parse_listing_page(self, html: str) -> List[Dict]:
        """Parsea la pagina de listado de CarrosRD"""
        soup = BeautifulSoup(html, 'html.parser')
        vehicles = []
        
        # Selectores para CarrosRD
        selectors = [
            '.car-item',
            '.vehicle-card',
            '.listing-card',
            '[data-car]',
            '.search-result-item',
            '.car-card',
        ]
        
        vehicle_elements = []
        for selector in selectors:
            vehicle_elements = soup.select(selector)
            if vehicle_elements:
                break
        
        # Fallback: buscar por estructura
        if not vehicle_elements:
            for article in soup.find_all('article'):
                if article.find(string=re.compile(r'US\$|\$|USD')):
                    vehicle_elements.append(article)
        
        for element in vehicle_elements:
            try:
                vehicle = self._parse_vehicle_element(element)
                if vehicle and vehicle.get('precio_usd', 0) > 0:
                    vehicles.append(vehicle)
            except Exception as e:
                logger.debug(f"Error parseando vehiculo CarrosRD: {e}")
                continue
        
        return vehicles
    
    def _parse_vehicle_element(self, element) -> Optional[Dict]:
        """Parsea un elemento de vehiculo de CarrosRD"""
        vehicle = {
            'source': 'carrosrd',
            'fecha_extraccion': datetime.now().isoformat(),
        }
        
        # Precio
        price_selectors = [
            '.price',
            '.car-price',
            '[class*="price"]',
            '.amount',
        ]
        
        price_text = self._extract_text(element, price_selectors)
        if price_text:
            vehicle['precio_usd'] = self._parse_price(price_text)
            vehicle['precio_original'] = vehicle['precio_usd']
            vehicle['moneda_original'] = 'USD'
        
        # Titulo
        title_selectors = [
            'h2',
            'h3',
            '.car-title',
            '.title',
            '.car-name',
        ]
        
        title = self._extract_text(element, title_selectors)
        if title:
            marca, modelo, submodelo = self._parse_title(title)
            vehicle['marca'] = marca
            vehicle['modelo'] = modelo
            vehicle['submodelo'] = submodelo
        
        # Año
        year_selectors = [
            '.year',
            '.car-year',
            '[class*="year"]',
        ]
        
        year_text = self._extract_text(element, year_selectors)
        if year_text:
            vehicle['año'] = self._parse_year(year_text)
        elif title:
            year_match = re.search(r'\b(19|20)\d{2}\b', title)
            if year_match:
                vehicle['año'] = int(year_match.group())
        
        # Kilometraje
        mileage_selectors = [
            '.mileage',
            '.km',
            '.kilometraje',
            '[class*="mileage"]',
        ]
        
        mileage_text = self._extract_text(element, mileage_selectors)
        if mileage_text:
            vehicle['kilometraje'] = self._parse_mileage(mileage_text)
        
        # Imagen
        img = element.find('img')
        if img:
            vehicle['imagen_url'] = img.get('src') or img.get('data-src') or img.get('data-lazy-src')
        
        # URL detalle
        link = element.find('a', href=True)
        if link:
            vehicle['url_detalle'] = urljoin(self.BASE_URL, link['href'])
        
        # Ubicacion
        location_selectors = [
            '.location',
            '.ciudad',
            '.place',
            '[class*="location"]',
        ]
        
        location = self._extract_text(element, location_selectors)
        if location:
            vehicle['ubicacion'] = location
        
        # Condicion
        condition_selectors = [
            '.condition',
            '.estado',
            '[class*="condition"]',
        ]
        
        condition = self._extract_text(element, condition_selectors)
        if condition:
            vehicle['condicion'] = 'Nuevo' if 'nuevo' in condition.lower() else 'Usado'
        else:
            vehicle['condicion'] = 'Usado'
        
        # Validar
        if not vehicle.get('marca') or not vehicle.get('precio_usd'):
            return None
        
        if not vehicle.get('año'):
            vehicle['año'] = datetime.now().year
        
        return vehicle
    
    @staticmethod
    def _extract_text(element, selectors: List[str]) -> Optional[str]:
        """Extrae texto probando multiples selectores"""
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
        """Parsea precio"""
        cleaned = price_text.replace('US$', '').replace('USD', '').replace('$', '')
        cleaned = cleaned.replace(',', '').replace(' ', '')
        match = re.search(r'[\d.]+', cleaned)
        if match:
            try:
                return float(match.group())
            except ValueError:
                pass
        return 0.0
    
    @staticmethod
    def _parse_title(title: str) -> tuple:
        """Parsea titulo para marca, modelo, submodelo"""
        parts = title.split()
        
        if len(parts) >= 2:
            marca = parts[0]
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
        """Extrae año"""
        match = re.search(r'\b(19|20)\d{2}\b', year_text)
        if match:
            year = int(match.group())
            if 1950 <= year <= datetime.now().year + 1:
                return year
        return datetime.now().year
    
    @staticmethod
    def _parse_mileage(mileage_text: str) -> int:
        """Parsea kilometraje"""
        cleaned = mileage_text.lower().replace('km', '').replace('miles', '').replace(',', '').replace(' ', '')
        match = re.search(r'\d+', cleaned)
        if match:
            try:
                return int(match.group())
            except ValueError:
                pass
        return 0
    
    def save_to_db(self, vehicles: List[Dict]):
        """PRO-002: Persiste vehiculos scrapeados en la base de datos."""
        from models.database import SessionLocal
        from models.vehicle import Vehicle as VehicleModel
        
        db = SessionLocal()
        try:
            for v in vehicles:
                vehicle = VehicleModel(
                    source=v.get('source', 'carrosrd'),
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
            logger.info(f"Guardados {len(vehicles)} vehiculos de CarrosRD en BD")
        except Exception as e:
            logger.error(f"Error guardando vehiculos de CarrosRD en BD: {e}")
            db.rollback()
        finally:
            db.close()


# Instancia global
carrosrd_scraper = CarrosRDScraper()
