from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text, Index
from sqlalchemy.sql import func
from .database import Base


class Vehicle(Base):
    """Modelo de vehiculo extraido de los sitios web"""
    __tablename__ = "vehicles"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(String(50), nullable=False, index=True, comment="supercarros o carrosrd")
    external_id = Column(String(100), nullable=True, comment="ID original del sitio")
    
    # Informacion del vehiculo
    marca = Column(String(100), nullable=False, index=True)
    modelo = Column(String(100), nullable=False, index=True)
    submodelo = Column(String(200), nullable=True, index=True)
    año = Column(Integer, nullable=False, index=True)
    
    # Precio (siempre almacenado en USD)
    precio_usd = Column(Float, nullable=False)
    precio_original = Column(Float, nullable=True)
    moneda_original = Column(String(10), nullable=True, default="USD")
    
    # Detalles
    condicion = Column(String(20), nullable=True, default="Usado")  # Nuevo, Usado
    kilometraje = Column(Integer, nullable=True)
    transmision = Column(String(50), nullable=True)
    combustible = Column(String(50), nullable=True)
    color = Column(String(50), nullable=True)
    
    # Ubicacion y contacto
    ubicacion = Column(String(100), nullable=True)
    vendedor = Column(String(200), nullable=True)
    telefono = Column(String(50), nullable=True)
    
    # Media
    imagen_url = Column(Text, nullable=True)
    url_detalle = Column(Text, nullable=True)
    
    # Metadata
    fecha_publicacion = Column(DateTime, nullable=True)
    fecha_extraccion = Column(DateTime, server_default=func.now())
    activo = Column(Boolean, default=True)
    
    # Indices compuestos para busquedas rapidas
    __table_args__ = (
        Index('idx_vehiculo_busqueda', 'marca', 'modelo', 'año'),
        Index('idx_vehiculo_precio', 'precio_usd'),
        Index('idx_vehiculo_activo', 'activo', 'source'),
    )
    
    def to_dict(self):
        return {
            "id": self.id,
            "source": self.source,
            "marca": self.marca,
            "modelo": self.modelo,
            "submodelo": self.submodelo,
            "año": self.año,
            "precio_usd": self.precio_usd,
            "precio_original": self.precio_original,
            "moneda_original": self.moneda_original,
            "condicion": self.condicion,
            "kilometraje": self.kilometraje,
            "transmision": self.transmision,
            "combustible": self.combustible,
            "color": self.color,
            "ubicacion": self.ubicacion,
            "vendedor": self.vendedor,
            "telefono": self.telefono,
            "imagen_url": self.imagen_url,
            "url_detalle": self.url_detalle,
            "fecha_publicacion": self.fecha_publicacion.isoformat() if self.fecha_publicacion else None,
            "fecha_extraccion": self.fecha_extraccion.isoformat() if self.fecha_extraccion else None,
        }


class PriceHistory(Base):
    """Historial de precios para analisis de tendencias"""
    __tablename__ = "price_history"

    id = Column(Integer, primary_key=True, index=True)
    vehicle_id = Column(Integer, nullable=False, index=True)
    precio_usd = Column(Float, nullable=False)
    fecha_registro = Column(DateTime, server_default=func.now())
    
    # Fuente del cambio (scraping, manual, etc)
    source = Column(String(50), default="scraping")


class ExchangeRate(Base):
    """Tasa de cambio del BCRD historica"""
    __tablename__ = "exchange_rates"

    id = Column(Integer, primary_key=True, index=True)
    tasa_compra = Column(Float, nullable=False)
    tasa_venta = Column(Float, nullable=False)
    fecha = Column(DateTime, nullable=False)
    fuente = Column(String(100), default="BCRD")
    fecha_registro = Column(DateTime, server_default=func.now())
