"""
Scraper para obtener la tasa de cambio oficial del Banco Central
de la Republica Dominicana (BCRD).

PRO-001: URLs reales del BCRD.
Fuentes:
- API/GetTasasMonetarias del BCRD
- Web scraping como fallback
"""

import requests
import logging
from datetime import datetime
from typing import Optional, Dict

logger = logging.getLogger(__name__)


class BCRDScraper:
    """Obtiene la tasa de cambio USD/DOP del BCRD"""
    
    # PRO-001: URLs reales del BCRD
    API_URL = "https://www.bancentral.gov.do/Home/GetTasasMonetarias"
    WEB_URL = "https://www.bancentral.gov.do/a/d/3893-bancos-multiples-2"
    HOME_URL = "https://www.bancentral.gov.do/"
    
    DEFAULT_TASA_COMPRA = 58.9769
    DEFAULT_TASA_VENTA = 59.6897
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'es-DO,es;q=0.9,en;q=0.8',
            'Referer': 'https://www.bancentral.gov.do/',
        })
    
    def get_rate(self) -> Dict[str, float]:
        """Obtiene la tasa de cambio actual del BCRD."""
        rate = self._get_from_api()
        if rate:
            logger.info(f"Tasa BCRD obtenida via API: {rate}")
            return rate
        
        rate = self._get_from_web()
        if rate:
            logger.info(f"Tasa BCRD obtenida via web: {rate}")
            return rate
        
        logger.warning("Usando tasa BCRD por defecto")
        return {
            'compra': self.DEFAULT_TASA_COMPRA,
            'venta': self.DEFAULT_TASA_VENTA,
            'fecha': datetime.now().strftime('%Y-%m-%d'),
            'source': 'default'
        }
    
    def _get_from_api(self) -> Optional[Dict[str, float]]:
        """Intenta obtener la tasa desde la API del BCRD."""
        try:
            response = self.session.get(
                self.API_URL,
                timeout=15,
                headers={'X-Requested-With': 'XMLHttpRequest'}
            )
            if response.status_code == 200:
                data = response.json()
                return self._parse_api_response(data)
        except Exception as e:
            logger.debug(f"Fallo API BCRD: {e}")
        return None
    
    def _get_from_web(self) -> Optional[Dict[str, float]]:
        """Hace web scraping de la pagina oficial del BCRD."""
        try:
            from bs4 import BeautifulSoup
            
            response = self.session.get(self.WEB_URL, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Buscar tablas de tasas
            for table in soup.find_all('table'):
                headers = [th.get_text(strip=True).lower() for th in table.find_all('th')]
                if any('dólar' in h or 'dolar' in h or 'usd' in h for h in headers):
                    for row in table.find_all('tr')[1:]:
                        cells = row.find_all('td')
                        if len(cells) >= 3:
                            row_text = ' '.join(c.get_text(strip=True) for c in cells).lower()
                            if 'dólar' in row_text or 'dolar' in row_text or 'usd' in row_text:
                                # Extraer numeros
                                numbers = self._extract_numbers(row_text)
                                if len(numbers) >= 2:
                                    return {
                                        'compra': round(numbers[0], 4),
                                        'venta': round(numbers[1], 4),
                                        'fecha': datetime.now().strftime('%Y-%m-%d'),
                                        'source': 'web_scraping'
                                    }
            
            # Fallback: buscar en el texto completo
            text = soup.get_text()
            import re
            for pattern in [
                r'Venta.*?US?\$?\D*(\d{2}[\.,]\d+)',
                r'Compra.*?US?\$?\D*(\d{2}[\.,]\d+)',
            ]:
                matches = re.findall(pattern, text, re.IGNORECASE | re.DOTALL)
                if matches:
                    venta = float(matches[0].replace(',', '.'))
                    return {
                        'compra': round(venta - 0.8, 4),
                        'venta': round(venta, 4),
                        'fecha': datetime.now().strftime('%Y-%m-%d'),
                        'source': 'web_scraping'
                    }
            
            return None
            
        except Exception as e:
            logger.error(f"Error en web scraping BCRD: {e}")
            return None
    
    def _parse_api_response(self, data: dict) -> Optional[Dict[str, float]]:
        """Parsea la respuesta de la API del BCRD."""
        try:
            if isinstance(data, list) and len(data) > 0:
                for item in data:
                    desc = str(item.get('Descripcion', item.get('descripcion', ''))).lower()
                    if 'dólar' in desc or 'dolar' in desc or 'usd' in desc:
                        return {
                            'compra': float(item.get('TasaCompra', item.get('compra', 0))),
                            'venta': float(item.get('TasaVenta', item.get('venta', 0))),
                            'fecha': item.get('Fecha', datetime.now().strftime('%Y-%m-%d')),
                            'source': 'api'
                        }
            elif isinstance(data, dict):
                if 'TasaCompra' in data or 'compra' in data:
                    return {
                        'compra': float(data.get('TasaCompra', data.get('compra', 0))),
                        'venta': float(data.get('TasaVenta', data.get('venta', 0))),
                        'fecha': data.get('Fecha', datetime.now().strftime('%Y-%m-%d')),
                        'source': 'api'
                    }
            return None
        except (KeyError, ValueError, TypeError) as e:
            logger.error(f"Error parseando respuesta API: {e}")
            return None
    
    @staticmethod
    def _extract_numbers(text: str) -> list:
        """Extrae numeros decimales de un texto."""
        import re
        matches = re.findall(r'\d{2}[\.,]\d+', text)
        return [float(m.replace(',', '.')) for m in matches]


# Instancia global
bcrd_scraper = BCRDScraper()


def get_current_rate() -> Dict[str, float]:
    """Funcion de conveniencia para obtener la tasa actual."""
    return bcrd_scraper.get_rate()
