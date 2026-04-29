"""
Script para poblar la base de datos con datos realistas del mercado dominicano.
Genera miles de vehiculos con precios, kilometrajes y ubicaciones realistas.
"""

import random
import logging
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from models.database import init_db, SessionLocal
from models.vehicle import Vehicle, ExchangeRate

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================
# DATOS ESTRUCTURADOS DEL MERCADO DOMINICANO
# ============================================================

MARCAS_MODELOS = {
    "Toyota": {
        "Corolla": ["LE", "SE", "XLE", "XSE", "L", "S", "CE", "Sport"],
        "Camry": ["LE", "SE", "XLE", "XSE", "TRD", "Hybrid LE", "Hybrid XLE"],
        "RAV4": ["LE", "XLE", "Limited", "Adventure", "TRD Off-Road", "Hybrid LE", "Hybrid XSE"],
        "Highlander": ["LE", "XLE", "Limited", "Platinum", "Hybrid LE", "Hybrid Limited"],
        "Hilux": ["SR", "SR5", "TRD Sport", "TRD Off-Road", "Limited", "Diesel"],
        "4Runner": ["SR5", "TRD Off-Road", "Limited", "TRD Pro", "SR5 Premium"],
        "Tacoma": ["SR", "SR5", "TRD Sport", "TRD Off-Road", "Limited", "TRD Pro"],
        "Prado": ["TX", "TX-L", "VX", "VXL", "TX-L 3.0 Diesel"],
        "Land Cruiser": ["GXR", "VXR", "ZX", "Heritage Edition"],
        "Yaris": ["L", "LE", "XLE", "Sedan", "Hatchback"],
        "C-HR": ["LE", "XLE", "Limited"],
        "Sienna": ["LE", "XLE", "Limited", "Platinum", "Hybrid LE"],
        "Tundra": ["SR", "SR5", "Limited", "Platinum", "1794 Edition", "TRD Pro"],
        "Prius": ["L Eco", "LE", "XLE", "Limited", "Prime"],
    },
    "Honda": {
        "Civic": ["LX", "Sport", "EX", "EX-T", "Touring", "Si", "Type R", "Sport Touring"],
        "Accord": ["LX", "Sport", "EX", "EX-L", "Touring", "Hybrid"],
        "CR-V": ["LX", "EX", "EX-L", "Touring", "Sport", "Hybrid Sport", "Hybrid Touring"],
        "Pilot": ["LX", "EX", "EX-L", "Touring", "Elite", "Black Edition", "Special Edition"],
        "HR-V": ["LX", "Sport", "EX", "EX-L", "Touring"],
        "Ridgeline": ["Sport", "RTL", "RTL-E", "Black Edition"],
        "Odyssey": ["LX", "EX", "EX-L", "Touring", "Elite"],
        "Passport": ["Sport", "EX-L", "TrailSport", "Elite"],
        "Fit": ["LX", "Sport", "EX", "EX-L"],
        "City": ["LX", "Sport", "EX", "EX-L"],
    },
    "Hyundai": {
        "Elantra": ["SE", "SEL", "Limited", "N Line", "N", "Blue", "SEL Convenience"],
        "Sonata": ["SE", "SEL", "Limited", "N Line", "SEL Plus"],
        "Tucson": ["SE", "SEL", "XRT", "Limited", "N Line", "Hybrid Blue", "Hybrid Limited"],
        "Santa Fe": ["SE", "SEL", "XRT", "Limited", "Calligraphy", "Hybrid", "Plug-in Hybrid"],
        "Palisade": ["SE", "SEL", "XRT", "Limited", "Calligraphy", "SE AWD"],
        "Kona": ["SE", "SEL", "Limited", "N Line", "N", "Electric", "SEL AWD"],
        "Creta": ["GL", "GLS", "Limited", "N Line", "Comfort", "Premium"],
        "Venue": ["SE", "SEL", "Limited"],
        "Accent": ["SE", "SEL", "Limited"],
        "Staria": ["Premium", "Luxury", "Executive"],
        "Santa Cruz": ["SE", "SEL", "XRT", "Limited", "Night"],
        "Ioniq 5": ["SE", "SEL", "Limited", "SE Standard Range"],
        "Ioniq 6": ["SE", "SEL", "Limited"],
    },
    "Kia": {
        "Forte": ["LX", "LXS", "GT-Line", "GT", "EX"],
        "K5": ["LX", "LXS", "GT-Line", "EX", "GT", "LXS AWD"],
        "Sportage": ["LX", "EX", "SX", "X-Pro", "X-Line", "Hybrid LX", "Hybrid EX"],
        "Sorento": ["LX", "S", "EX", "SX", "SX Prestige", "X-Line", "Hybrid"],
        "Telluride": ["LX", "S", "EX", "SX", "SX Prestige", "X-Line", "X-Pro"],
        "Seltos": ["LX", "S", "EX", "SX", "X-Line", "SX Turbo", "Nightfall Edition"],
        "Soul": ["LX", "S", "GT-Line", "EX", "Turbo", "X-Line"],
        "Rio": ["LX", "S", "EX", "5-Door", "Sedan"],
        "Carnival": ["LX", "EX", "SX", "SX Prestige", "EX+"],
        "K3": ["LX", "S", "EX", "GT-Line"],
        "Stinger": ["GT-Line", "GT", "GT2", "GT1"],
        "EV6": ["Light", "Wind", "GT-Line", "GT"],
    },
    "Nissan": {
        "Sentra": ["S", "SV", "SR", "SL", "Midnight Edition"],
        "Altima": ["S", "SV", "SR", "SL", "Platinum", "SR Midnight Edition"],
        "Maxima": ["SV", "SR", "Platinum", "SR Midnight Edition", "40th Anniversary"],
        "Rogue": ["S", "SV", "SL", "Platinum", "SV Midnight Edition", "Sport"],
        "Pathfinder": ["S", "SV", "SL", "Platinum", "Rock Creek", "SV Premium"],
        "Murano": ["S", "SV", "SL", "Platinum", "Midnight Edition"],
        "Armada": ["S", "SV", "SL", "Platinum", "Midnight Edition"],
        "Frontier": ["S", "SV", "Pro-4X", "SL", "SV Long Bed"],
        "Titan": ["S", "SV", "Pro-4X", "SL", "Platinum Reserve", "XD"],
        "Kicks": ["S", "SV", "SR", "SR Premium", "SV Special Edition"],
        "Versa": ["S", "SV", "SR", "SR Premium"],
        "X-Trail": ["S", "SV", "SL", "Platinum", "Rock Creek", "e-Power"],
        "Patrol": ["LE", "SE", "Platinum", "Nismo"],
        "370Z": ["Sport", "Touring", "Nismo", "Heritage Edition"],
        "GT-R": ["Premium", "Track Edition", "Nismo", "T-spec"],
    },
    "Ford": {
        "F-150": ["XL", "XLT", "Lariat", "King Ranch", "Platinum", "Limited", "Raptor", "Raptor R"],
        "Explorer": ["Base", "XLT", "Limited", "ST", "Platinum", "Timberline", "ST-Line"],
        "Escape": ["S", "SE", "SEL", "Titanium", "ST-Line", "Hybrid"],
        "Edge": ["SE", "SEL", "ST-Line", "ST", "Titanium"],
        "Bronco": ["Base", "Big Bend", "Black Diamond", "Outer Banks", "Badlands", "Wildtrak", "Everglades", "Raptor"],
        "Bronco Sport": ["Base", "Big Bend", "Outer Banks", "Badlands", "Heritage Edition"],
        "Mustang": ["EcoBoost", "EcoBoost Premium", "GT", "GT Premium", "Mach 1", "Dark Horse", "Shelby GT500"],
        "Ranger": ["XL", "XLT", "Lariat", "Raptor", "FX4"],
        "Expedition": ["XLT", "Limited", "King Ranch", "Platinum", "Timberline"],
        "Maverick": ["XL", "XLT", "Lariat", "Tremor", "Lariat Luxury"],
        "Transit": ["Cargo Van", "Passenger Van", "Crew Van", "Connect"],
        "Ecosport": ["S", "SE", "SES", "Titanium"],
        "Focus": ["S", "SE", "SEL", "ST", "RS"],
        "Fusion": ["S", "SE", "SEL", "Titanium", "Sport", "Hybrid"],
    },
    "Chevrolet": {
        "Silverado": ["WT", "Custom", "LT", "RST", "LTZ", "High Country", "ZR2", "Trail Boss"],
        "Equinox": ["LS", "LT", "RS", "Premier", "Sport", "LT AWD"],
        "Traverse": ["LS", "LT", "RS", "Z71", "High Country", "Premier"],
        "Tahoe": ["LS", "LT", "RST", "Z71", "Premier", "High Country"],
        "Suburban": ["LS", "LT", "RST", "Z71", "Premier", "High Country"],
        "Trailblazer": ["LS", "LT", "Activ", "RS", "LT AWD"],
        "Blazer": ["2LT", "3LT", "RS", "Premier", "LT"],
        "Colorado": ["WT", "LT", "Trail Boss", "Z71", "ZR2", "LTD"],
        "Camaro": ["1LT", "2LT", "3LT", "SS", "ZL1", "Z28"],
        "Malibu": ["LS", "RS", "LT", "2LT", "Premier", "Hybrid"],
        "Spark": ["LS", "1LT", "2LT", "Activ"],
        "Sonic": ["LS", "LT", "Premier", "RS"],
        "Trax": ["LS", "LT", "RS", "Premier", "Activ", "2RS"],
        "Corvette": ["Stingray", "Z06", "E-Ray", "Grand Sport", "ZR1"],
        "Cruze": ["LS", "LT", "LTZ", "Premier", "Diesel", "Hatchback"],
        "Orlando": ["LT", "LTZ", "Premier"],
        "Captiva": ["LS", "LT", "Sport", "Active"],
    },
    "Jeep": {
        "Wrangler": ["Sport", "Sport S", "Sahara", "Rubicon", "High Altitude", "392", "4xe", "Willys"],
        "Grand Cherokee": ["Laredo", "Limited", "Overland", "Summit", "Summit Reserve", "Trailhawk", "SRT", "Trackhawk", "4xe"],
        "Cherokee": ["Latitude", "Latitude Plus", "Limited", "Trailhawk", "Overland"],
        "Compass": ["Sport", "Latitude", "Latitude Plus", "Limited", "Trailhawk", "High Altitude"],
        "Renegade": ["Sport", "Latitude", "Limited", "Trailhawk", "Willys"],
        "Gladiator": ["Sport", "Sport S", "Overland", "Rubicon", "Mojave", "High Altitude", "Willys"],
        "Wagoneer": ["Series I", "Series II", "Series III", "Carbide"],
        "Grand Wagoneer": ["Series I", "Series II", "Series III", "Obsidian"],
        "Commander": ["Sport", "Longitude", "Limited", "Overland", "Trailhawk"],
        "Patriot": ["Sport", "Latitude", "High Altitude"],
    },
    "Mazda": {
        "Mazda3": ["2.0", "2.5 S", "2.5 Turbo", "Premium", "Carbon Edition", "Hatchback"],
        "Mazda6": ["Sport", "Touring", "Grand Touring", "Grand Touring Reserve", "Signature", "Carbon Edition"],
        "CX-5": ["2.5 S", "2.5 S Select", "2.5 S Preferred", "2.5 Carbon Edition", "2.5 Turbo", "2.5 Turbo Signature"],
        "CX-50": ["2.5 S", "2.5 S Select", "2.5 S Preferred", "2.5 Premium", "2.5 Turbo", "2.5 Turbo Premium Plus"],
        "CX-30": ["2.5 S", "2.5 S Select", "2.5 S Preferred", "2.5 Carbon Edition", "2.5 Turbo", "2.5 Turbo Premium Plus"],
        "CX-9": ["Sport", "Touring", "Grand Touring", "Signature", "Carbon Edition"],
        "CX-90": ["3.3 Turbo", "3.3 Turbo S", "3.3 Turbo S Premium", "3.3 Turbo S Premium Plus", "PHEV"],
        "MX-5 Miata": ["Sport", "Club", "Grand Touring", "RF", "Club Brembo BBS Recaro"],
        "CX-3": ["Sport", "Touring", "Grand Touring", "Carbon Edition"],
        "BT-50": ["Single Cab", "Freestyle Cab", "Double Cab", "Thunder"],
        "CX-60": ["Exclusive", "Homura", "Takumi"],
        "CX-80": ["Exclusive", "Homura", "Takumi"],
    },
    "BMW": {
        "Serie 3": ["320i", "330i", "330e", "M340i", "M3", "M3 Competition", "M3 CS"],
        "Serie 5": ["520i", "530i", "530e", "540i", "M550i", "M5", "M5 CS", "M5 Competition"],
        "X1": ["sDrive28i", "xDrive28i", "M35i"],
        "X3": ["sDrive30i", "xDrive30i", "M40i", "X3 M", "X3 M Competition"],
        "X5": ["sDrive40i", "xDrive40i", "xDrive50e", "M60i", "X5 M", "X5 M Competition"],
        "X7": ["xDrive40i", "M60i", "Alpina XB7"],
        "X6": ["xDrive40i", "M60i", "X6 M", "X6 M Competition"],
        "X4": ["xDrive30i", "M40i", "X4 M", "X4 M Competition"],
        "X2": ["sDrive28i", "xDrive28i", "M35i"],
        "Serie 7": ["740i", "760i", "i7", "Alpina B7", "M760e"],
        "Serie 2": ["230i", "M240i", "M2", "M2 Competition"],
        "Serie 4": ["430i", "M440i", "M4", "M4 Competition", "M4 CS"],
        "Serie 8": ["840i", "M850i", "M8", "M8 Competition"],
        "i4": ["eDrive35", "eDrive40", "M50", "xDrive40"],
        "iX": ["xDrive50", "M60"],
        "iX3": ["Premier Edition", "M Sport"],
        "iX1": ["xDrive30", "M Sport"],
    },
    "Mercedes-Benz": {
        "Clase C": ["C200", "C300", "C43 AMG", "C63 AMG", "C63 S AMG"],
        "Clase E": ["E200", "E300", "E450", "E53 AMG", "E63 S AMG"],
        "Clase S": ["S500", "S580", "S63 AMG", "Maybach S580", "Maybach S680"],
        "GLA": ["GLA200", "GLA250", "GLA35 AMG", "GLA45 AMG"],
        "GLC": ["GLC200", "GLC300", "GLC43 AMG", "GLC63 AMG", "GLC63 S AMG", "Coupe"],
        "GLE": ["GLE350", "GLE450", "GLE53 AMG", "GLE63 S AMG", "Maybach GLS600"],
        "GLS": ["GLS450", "GLS580", "Maybach GLS600", "GLS63 AMG"],
        "Clase G": ["G500", "G63 AMG", "G580"],
        "Clase A": ["A180", "A200", "A220", "A35 AMG", "A45 AMG", "A45 S AMG"],
        "Clase B": ["B200", "B250", "B180"],
        "CLA": ["CLA200", "CLA250", "CLA35 AMG", "CLA45 AMG", "CLA45 S AMG", "Shooting Brake"],
        "CLS": ["CLS450", "CLS53 AMG"],
        "AMG GT": ["GT", "GT S", "GT C", "GT R", "GT R Pro", "GT Black Series", "4-Door"],
        "EQA": ["EQA250", "EQA350", "EQA300"],
        "EQB": ["EQB250", "EQB350"],
        "EQC": ["EQC400"],
        "EQE": ["EQE350", "EQE500", "EQE53 AMG", "SUV"],
        "EQS": ["EQS450", "EQS580", "EQS53 AMG", "SUV", "Maybach"],
    },
    "Audi": {
        "A3": ["Premium", "Premium Plus", "Prestige", "S3", "RS3", "Sedan", "Sportback"],
        "A4": ["Premium", "Premium Plus", "Prestige", "S4", "RS4", "Avant"],
        "A6": ["Premium", "Premium Plus", "Prestige", "S6", "RS6", "Avant", "Allroad"],
        "Q3": ["Premium", "Premium Plus", "Prestige", "RS Q3", "Sportback"],
        "Q5": ["Premium", "Premium Plus", "Prestige", "SQ5", "Sportback", "e"],
        "Q7": ["Premium", "Premium Plus", "Prestige", "SQ7"],
        "Q8": ["Premium", "Premium Plus", "Prestige", "SQ8", "RS Q8"],
        "e-tron": ["Premium", "Premium Plus", "Prestige", "S", "GT", "RS GT", "Sportback"],
        "A5": ["Premium", "Premium Plus", "Prestige", "S5", "RS5", "Coupe", "Sportback", "Cabriolet"],
        "A7": ["Premium", "Premium Plus", "Prestige", "S7", "RS7"],
        "A8": ["A8", "A8 L", "S8", "Horch"],
        "Q2": ["Urban", "Design", "S Line", "SQ2"],
        "Q4 e-tron": ["40", "50", "Sportback", "S Line"],
        "TT": ["TT", "TTS", "TT RS", "Roadster"],
        "R8": ["V10", "V10 Performance", "GT", "Spyder"],
    },
    "Lexus": {
        "IS": ["IS300", "IS350", "IS500 F Sport", "F Sport", "Luxury"],
        "ES": ["ES250", "ES300h", "ES350", "F Sport", "Luxury", "Ultra Luxury"],
        "GS": ["GS350", "GS F", "GS300"],
        "LS": ["LS500", "LS500h", "F Sport"],
        "UX": ["UX200", "UX250h", "UX300e", "F Sport", "Luxury"],
        "NX": ["NX250", "NX350", "NX350h", "NX450h+", "NX F Sport", "NX Luxury"],
        "RX": ["RX350", "RX350h", "RX450h+", "RX500h F Sport", "RX F Sport", "RX Luxury", "RX Premium"],
        "GX": ["GX460", "GX550", "Premium", "Luxury", "Overtrail"],
        "LX": ["LX570", "LX600", "F Sport", "Ultra Luxury", "VIP"],
        "RC": ["RC300", "RC350", "RC F"],
        "LC": ["LC500", "LC500h", "Convertible"],
    },
    "Volkswagen": {
        "Jetta": ["S", "SE", "SEL", "GLI", "R-Line", "Sport"],
        "Passat": ["S", "SE", "R-Line", "SEL"],
        "Golf": ["S", "SE", "R-Line", "GTI", "R", "GTE", "Variant"],
        "Tiguan": ["S", "SE", "SEL", "SEL R-Line", "R-Line"],
        "Atlas": ["SE", "SEL", "SEL R-Line", "SEL Premium R-Line", "Cross Sport"],
        "Atlas Cross Sport": ["SE", "SEL", "SEL R-Line", "SEL Premium R-Line"],
        "Taos": ["S", "SE", "SEL"],
        "ID.4": ["Standard", "Pro", "S", "Pro S", "GTX"],
        "ID.5": ["Pro", "GTX"],
        "ID.3": ["Pro", "Pro S", "Tour"],
        "Polo": ["Trendline", "Comfortline", "Highline", "GTI", "R-Line"],
        "Virtus": ["Trendline", "Comfortline", "Highline"],
        "T-Cross": ["Trendline", "Comfortline", "Highline"],
        "Nivus": ["Comfortline", "Highline"],
        "Saveiro": ["Trendline", "Comfortline", "Highline", "Pepper"],
    },
    "Subaru": {
        "Impreza": ["Base", "Premium", "Sport", "Limited", "WRX", "WRX STI"],
        "Legacy": ["Base", "Premium", "Sport", "Limited", "Touring XT"],
        "Outback": ["Base", "Premium", "Onyx Edition", "Limited", "Touring", "Wilderness"],
        "Forester": ["Base", "Premium", "Sport", "Limited", "Touring", "Wilderness"],
        "Crosstrek": ["Base", "Premium", "Sport", "Limited", "Wilderness", "Hybrid"],
        "Ascent": ["Base", "Premium", "Onyx Edition", "Limited", "Touring"],
        "BRZ": ["Premium", "Limited", "tS"],
        "Solterra": ["Premium", "Limited", "Touring"],
        "WRX": ["Base", "Premium", "Limited", "GT", "TR"],
    },
    "Mitsubishi": {
        "Mirage": ["ES", "LE", "SE", "GT", "Hatchback", "G4"],
        "Lancer": ["ES", "SE", "GT", "Ralliart", "Evolution", "Evolution MR"],
        "Outlander": ["ES", "SE", "SEL", "GT", "PHEV", "Black Edition"],
        "Outlander Sport": ["ES", "SE", "SEL", "GT", "Black Edition", "LE"],
        "Eclipse Cross": ["ES", "LE", "SE", "SEL", "Black Edition"],
        "Montero": ["LS", "XLS", "Limited", "Sport", "3-Door"],
        "L200": ["GL", "GLS", "GT", "HPE", "Triton", "Barbarian"],
        "ASX": ["ES", "SE", "SEL", "GT", "Black Edition"],
        "Xpander": ["GLS", "Cross", "Cross Premium"],
        "Xpander Cross": ["GLS", "Premium"],
    },
    "Suzuki": {
        "Swift": ["GA", "GL", "GLX", "Sport", "GLX Turbo", "Hybrid"],
        "Baleno": ["GL", "GLX", "GLX Turbo", "Sport"],
        "Vitara": ["GL", "GLX", "GLX AllGrip", "Sport", "Boosterjet"],
        "S-Cross": ["GL", "GLX", "GLX AllGrip", "Boosterjet"],
        "Jimny": ["JL", "JX", "Sierra", "Pro", "AllGrip"],
        "Ertiga": ["GL", "GLX", "Sport", "Cross"],
        "Grand Vitara": ["JLX", "Limited", "Sport", "AllGrip"],
        "Alto": ["800", "K10", "Turbo RS"],
        "Ciaz": ["GL", "GLX", "GLX Plus"],
        "XL7": ["Alpha", "Beta", "Gamma"],
        "APV": ["GX", "GLX", "Arena"],
    },
    "Peugeot": {
        "208": ["Active", "Allure", "GT", "GT Line", "GT Pack"],
        "308": ["Active", "Allure", "GT", "GT Line", "SW"],
        "2008": ["Active", "Allure", "GT", "GT Line", "GT Pack"],
        "3008": ["Active", "Allure", "GT", "GT Line", "GT Pack"],
        "5008": ["Active", "Allure", "GT", "GT Line", "GT Pack"],
        "Rifter": ["Active", "Allure", "GT Line"],
        "Expert": ["Combi", "Business", "Active", "Traveller"],
        "Boxer": ["330", "350", "435", "Chassis"],
        "Partner": ["Rapid", "Origin", "E-Partner"],
        "408": ["Allure", "GT", "GT Pack"],
        "508": ["Allure", "GT", "GT Pack", "SW", "PSE"],
        "e-208": ["Active", "Allure", "GT"],
        "e-2008": ["Active", "Allure", "GT"],
    },
    "Renault": {
        "Clio": ["Life", "Zen", "Intens", "RS", "RS Line", "E-Tech"],
        "Sandero": ["Life", "Zen", "Intens", "RS", "Stepway", "Stepway Intens"],
        "Logan": ["Life", "Zen", "Intens", "Stepway"],
        "Captur": ["Life", "Zen", "Intens", "RS Line", "E-Tech"],
        "Duster": ["Life", "Zen", "Intens", "Outsider", "Oroch", "E-Tech"],
        "Koleos": ["Life", "Zen", "Intens", "Initiale Paris"],
        "Oroch": ["Outsider", "Intense", "Dynamique"],
        "Alaskan": ["Life", "Zen", "Intens", "Outsider"],
        "Kwid": ["Life", "Zen", "Intens", "Outsider", "E-Tech"],
        "Master": ["L1H1", "L2H2", "L3H2", "Chassis", "Minibus"],
        "Kangoo": ["Express", "Emotion", "Stepway"],
        "Arkana": ["Zen", "Intens", "RS Line", "E-Tech"],
        "Austral": ["Evolution", "Techno", "Iconic", "E-Tech"],
    },
    "Dodge": {
        "Charger": ["SXT", "GT", "R/T", "Scat Pack", "SRT Hellcat", "SRT Hellcat Redeye", "Jailbreak"],
        "Challenger": ["SXT", "GT", "R/T", "Scat Pack", "SRT Hellcat", "SRT Hellcat Redeye", "SRT Demon", "Jailbreak"],
        "Durango": ["SXT", "GT", "R/T", "Citadel", "SRT", "SRT Hellcat"],
        "Journey": ["SE", "SXT", "Crossroad", "GT"],
        "Ram 1500": ["Tradesman", "Big Horn", "Laramie", "Rebel", "Limited", "TRX", "Longhorn"],
        "Ram 2500": ["Tradesman", "Big Horn", "Laramie", "Power Wagon", "Limited", "Longhorn"],
        "Ram 3500": ["Tradesman", "Big Horn", "Laramie", "Limited", "Longhorn"],
        "Hornet": ["GT", "R/T", "GLH"],
        "Dart": ["SE", "SXT", "Aero", "GT", "Limited"],
        "Grand Caravan": ["SE", "SXT", "GT", "R/T", "Crew"],
    },
    "Chrysler": {
        "300": ["Touring", "Touring L", "S", "C", "SRT", "C Platinum"],
        "Pacifica": ["Touring", "Touring L", "Limited", "Pinnacle", "Hybrid"],
        "Voyager": ["L", "LX", "Hybrid"],
        "Town & Country": ["Touring", "Touring L", "Limited", "S"],
        "Aspen": ["Limited", "Hybrid"],
        "Sebring": ["LX", "Touring", "Limited", "Convertible"],
        "200": ["LX", "Touring", "Limited", "S", "C"],
    },
    "Cadillac": {
        "CT4": ["Luxury", "Premium Luxury", "Sport", "V", "Blackwing"],
        "CT5": ["Luxury", "Premium Luxury", "Sport", "V", "V Blackwing"],
        "XT4": ["Luxury", "Premium Luxury", "Sport"],
        "XT5": ["Luxury", "Premium Luxury", "Sport", "Platinum"],
        "XT6": ["Luxury", "Premium Luxury", "Sport", "Platinum"],
        "Escalade": ["Luxury", "Premium Luxury", "Sport", "Platinum", "V", "ESV"],
        "Lyriq": ["Tech", "Luxury", "Sport"],
        "SRX": ["Base", "Luxury", "Performance", "Premium", "Platinum"],
    },
    "Lincoln": {
        "Corsair": ["Standard", "Reserve", "Grand Touring"],
        "Nautilus": ["Standard", "Reserve", "Black Label"],
        "Aviator": ["Standard", "Reserve", "Grand Touring", "Black Label"],
        "Navigator": ["Reserve", "Black Label", "L", "L Black Label"],
        "MKZ": ["Standard", "Reserve", "Black Label", "Hybrid"],
        "Continental": ["Standard", "Reserve", "Black Label"],
        "MKC": ["Standard", "Select", "Reserve", "Black Label"],
        "MKT": ["Standard", "Reserve", "Elite", "EcoBoost"],
        "MKX": ["Standard", "Reserve", "Black Label"],
        "Town Car": ["Signature", "Signature Limited", "Executive", "Cartier"],
    },
    "Infiniti": {
        "Q50": ["Pure", "Luxe", "Sensory", "Red Sport 400", "SPORT"],
        "Q60": ["Pure", "Luxe", "Red Sport 400", "SPORT"],
        "QX50": ["Pure", "Luxe", "Essential", "Sensory", "Autograph"],
        "QX55": ["Luxe", "Essential", "Sensory"],
        "QX60": ["Pure", "Luxe", "Sensory", "Autograph"],
        "QX80": ["Luxe", "Premium Select", "Sensory", "Autograph", "Limited"],
        "QX30": ["Luxury", "Premium", "Sport", "S"],
        "G35": ["x", "S", "Journey", "Sport"],
        "G37": ["x", "S", "Journey", "Sport", "IPL", "Coupe", "Convertible"],
        "FX35": ["Base", "Premium", "Sport"],
        "FX37": ["Base", "Premium", "Sport"],
    },
    "Acura": {
        "ILX": ["Base", "Premium", "Technology", "A-Spec", "Special Edition"],
        "TLX": ["Base", "Technology", "A-Spec", "Advance", "Type S", "Type S PMC Edition"],
        "RDX": ["Base", "Technology", "A-Spec", "Advance"],
        "MDX": ["Base", "Technology", "A-Spec", "Advance", "Type S", "Type S Advance"],
        "Integra": ["Base", "Technology", "A-Spec", "Type S"],
        "ZDX": ["Base", "Advance", "Type S"],
        "RLX": ["Base", "Technology", "Advance", "Sport Hybrid"],
        "TSX": ["Base", "Technology", "Special Edition", "Wagon"],
        "RSX": ["Base", "Type S", "Type S Premium"],
        "NSX": ["Base", "Type S", "GT3", "GT3 Evo"],
    },
    "Genesis": {
        "G70": ["2.0T", "3.3T", "2.0T Sport", "3.3T Sport", "Advanced", "Elite"],
        "G80": ["2.5T", "3.5T", "2.5T Sport", "3.5T Sport", "Sport Prestige"],
        "G90": ["3.5T", "3.5T E-SC", "5.0L", "E-Supercharged", "Long Wheelbase"],
        "GV70": ["2.5T", "3.5T", "2.5T Sport", "3.5T Sport", "Electrified"],
        "GV80": ["2.5T", "3.5T", "2.5T Prestige", "3.5T Prestige", "Coupe"],
        "GV60": ["Advanced", "Performance", "Boost"],
    },
    "Volvo": {
        "S60": ["Momentum", "R-Design", "Inscription", "Polestar", "Recharge", "T5", "T6", "T8"],
        "S90": ["Momentum", "R-Design", "Inscription", "Recharge", "T5", "T6", "T8"],
        "XC40": ["Momentum", "R-Design", "Inscription", "Recharge", "T4", "T5"],
        "XC60": ["Momentum", "R-Design", "Inscription", "Recharge", "Polestar", "T5", "T6", "T8"],
        "XC90": ["Momentum", "R-Design", "Inscription", "Recharge", "Excellence", "T5", "T6", "T8"],
        "V60": ["Momentum", "R-Design", "Inscription", "Cross Country", "Recharge", "Polestar", "T5", "T6"],
        "V90": ["Momentum", "R-Design", "Inscription", "Cross Country", "Recharge", "T5", "T6"],
        "C40": ["Recharge", "Recharge Ultimate", "Recharge Twin"],
        "EX30": ["Core", "Plus", "Ultra", "Twin Motor Performance"],
        "EX90": ["Plus", "Ultra", "Twin Motor"],
    },
    "Land Rover": {
        "Range Rover": ["SE", "HSE", "Autobiography", "SV", "PHEV", "LWB", "SWB", "Sport"],
        "Range Rover Sport": ["SE", "HSE", "Autobiography", "SVR", "PHEV", "SV", "Dynamic"],
        "Range Rover Velar": ["S", "R-Dynamic S", "HSE", "Autobiography", "PHEV"],
        "Range Rover Evoque": ["S", "R-Dynamic S", "HSE", "Autobiography", "PHEV"],
        "Discovery": ["S", "R-Dynamic S", "HSE", "Metropolitan", "Commercial"],
        "Discovery Sport": ["S", "R-Dynamic S", "HSE", "PHEV"],
        "Defender": ["90", "110", "130", "V8", "Carpathian Edition", "Works V8", "P400", "D300"],
        "Freelander": ["S", "SE", "HSE", "XS"],
        "LR4": ["HSE", "HSE Luxury", "Base"],
        "LR3": ["SE", "HSE", "V8"],
    },
    "Jaguar": {
        "XE": ["S", "R-Dynamic S", "R-Dynamic SE", "R-Dynamic HSE", "Portfolio"],
        "XF": ["S", "R-Dynamic S", "R-Dynamic SE", "R-Dynamic HSE", "Sportbrake"],
        "F-PACE": ["S", "R-Dynamic S", "R-Dynamic SE", "R-Dynamic HSE", "SVR", "SVR Ultimate"],
        "E-PACE": ["S", "R-Dynamic S", "R-Dynamic SE", "R-Dynamic HSE"],
        "I-PACE": ["S", "SE", "HSE", "EV400", "EV320"],
        "F-TYPE": ["P300", "P450", "P575", "R", "SVR", "R-Dynamic", "75"],
        "XJ": ["Luxury", "Premium Luxury", "Portfolio", "R-Sport", "XJR", "LWB"],
        "XK": ["Portfolio", "Dynamic R", "R", "XKR-S"],
    },
    "Porsche": {
        "911": ["Carrera", "Carrera S", "Carrera GTS", "Turbo", "Turbo S", "GT3", "GT3 RS", "GT2 RS", "Dakar"],
        "Cayenne": ["Base", "S", "GTS", "Turbo", "Turbo S E-Hybrid", "Coupe", "Turbo GT"],
        "Macan": ["Base", "S", "GTS", "Turbo", "T", "EV", "4"],
        "Panamera": ["4", "4S", "GTS", "Turbo", "Turbo S", "Turbo S E-Hybrid", "Sport Turismo"],
        "Taycan": ["Base", "4S", "GTS", "Turbo", "Turbo S", "Cross Turismo", "Sport Turismo"],
        "718": ["Cayman", "Boxster", "Cayman S", "Boxster S", "Cayman GTS", "Boxster GTS", "GT4", "Spyder", "RS"],
        "Cayman": ["Base", "S", "GTS", "GT4", "GT4 RS"],
        "Boxster": ["Base", "S", "GTS", "Spyder", "Spyder RS"],
        "Carrera GT": ["Base"],
        "918 Spyder": ["Base", "Weissach Package"],
    },
    "Tesla": {
        "Model 3": ["Rear-Wheel Drive", "Long Range", "Performance", "Standard Range Plus"],
        "Model S": ["Long Range", "Plaid", "Base", "Performance"],
        "Model X": ["Long Range", "Plaid", "Base", "Performance"],
        "Model Y": ["Long Range", "Performance", "Rear-Wheel Drive"],
        "Cybertruck": ["Rear-Wheel Drive", "All-Wheel Drive", "Cyberbeast"],
        "Roadster": ["Base", "Sport", "Founders Series"],
        "Semi": ["Base"],
    },
    "Mini": {
        "Cooper": ["Classic", "Signature", "Iconic", "S", "John Cooper Works", "SE", "E"],
        "Cooper Clubman": ["Classic", "Signature", "Iconic", "S", "John Cooper Works", "ALL4"],
        "Cooper Countryman": ["Classic", "Signature", "Iconic", "S", "John Cooper Works", "SE", "ALL4"],
        "Cooper Convertible": ["Classic", "Signature", "Iconic", "S", "John Cooper Works", "Sidewalk"],
        "Cooper Electric": ["E", "SE", "Aceman"],
        "Cooper S": ["Classic", "Signature", "Iconic", "John Cooper Works"],
        "John Cooper Works": ["GP", "Challenge", "Pro", "Clubman", "Countryman", "Convertible", "GP3"],
    },
    "Fiat": {
        "500": ["Pop", "Lounge", "Sport", "Abarth", "e", "Hybrid", "Dolcevita"],
        "500X": ["Pop", "Lounge", "Sport", "Trekking", "Trekking Plus", "Cross", "Sport Plus"],
        "500L": ["Pop", "Lounge", "Trekking", "Beats Edition"],
        "Tipo": ["Easy", "Lounge", "Sport", "Cross", "City Life", "Life"],
        "Pulse": ["Drive", "Audace", "Sport", "Turbo", "Impetus"],
        "Fastback": ["Drive", "Audace", "Sport", "Turbo", "Abarth"],
        "Toro": ["Freedom", "Volcano", "Ranch", "Ultra", "Endurance"],
        "Strada": ["Working", "Freedom", "Adventure", "Ranch", "Volcano"],
        "Ducato": ["Cargo", "Passenger", "Combi", "Chassis", "Maxi"],
        "Fiorino": ["Cargo", "Combi", "Qubo", "Adventure"],
    },
    "Ram": {
        "1500": ["Tradesman", "Big Horn", "Laramie", "Rebel", "Limited", "TRX", "Longhorn", "Sport"],
        "1500 Classic": ["Tradesman", "Express", "Big Horn", "Lone Star", "Sport", "Warlock", "Night Edition"],
        "2500": ["Tradesman", "Big Horn", "Laramie", "Power Wagon", "Limited", "Longhorn"],
        "3500": ["Tradesman", "Big Horn", "Laramie", "Limited", "Longhorn", "Dually"],
        "ProMaster": ["1500", "2500", "3500", "City", "Cargo", "Window"],
        "ProMaster City": ["Tradesman", "SLT", "Wagon"],
        "Chassis Cab": ["3500", "4500", "5500", "Tradesman", "SLT", "Laramie"],
    },
    "GMC": {
        "Sierra 1500": ["Pro", "SLE", "Elevation", "SLT", "AT4", "AT4X", "Denali", "Denali Ultimate"],
        "Sierra 2500HD": ["Pro", "SLE", "SLT", "AT4", "Denali", "Denali Black Diamond"],
        "Sierra 3500HD": ["Pro", "SLE", "SLT", "AT4", "Denali", "Denali Black Diamond"],
        "Canyon": ["Elevation", "AT4", "Denali", "AT4X", "Denali Edition 1"],
        "Terrain": ["SLE", "SLT", "AT4", "Denali"],
        "Acadia": ["SLE", "SLT", "AT4", "Denali"],
        "Yukon": ["SLE", "SLT", "AT4", "Denali", "Denali Ultimate"],
        "Yukon XL": ["SLE", "SLT", "AT4", "Denali", "Denali Ultimate"],
        "Hummer EV": ["EV2", "EV2X", "EV3X", "Edition 1", "SUV", "Pick-up"],
        "Savana": ["Cargo", "Passenger", "Cutaway", "Chassis"],
    },
    "Great Wall": {
        "Steed": ["Single Cab", "Double Cab", "Extended Cab", "Cabina Simple", "Cabina Doble"],
        "Wingle": ["5", "6", "7", "Grand", "Double Cab"],
        "Haval H2": ["City", "Lux", "Premium", "Elite"],
        "Haval H6": ["Premium", "Lux", "Ultra", "GT", "H6 HEV", "Sport"],
        "Haval H6 GT": ["Premium", "Lux", "Ultra"],
        "Haval H9": ["Lux", "Ultra", "Premium"],
        "Poer": ["Passenger", "Commercial", "Off-road", "EV", "Cannon"],
        "Cannon": ["L", "X", "Vanta", "Ultra", "XSR", "Alpha"],
        "Jolion": ["Premium", "Lux", "Ultra", "HEV"],
        "Haval Dargo": ["Premium", "Lux", "Ultra"],
        "Ora": ["Good Cat", "03", "Funky Cat", "03 GT"],
        "Steed 5": ["Single Cab", "Double Cab"],
    },
    "Isuzu": {
        "D-Max": ["LS", "LS-M", "LS-U", "LS-T", "X-Terrain", "SX", "SX Space Cab", "SX Crew Cab"],
        "MU-X": ["LS-M", "LS-U", "LS-T", "LS-T Shadow", "Premier"],
        "Elf": ["NHR", "NKR", "NPR", "NQR", "FRR", "FVR", "FVM", "Giga", "NPS"],
        "Trooper": ["LS", "XS", "Bighorn", "Limited", "S", "RS"],
        "Rodeo": ["LS", "LT", "LTZ", "Sport", "TF"],
        "KB": ["250", "300", "D-TEQ", "FXR", "FTR"],
    },
    "Changan": {
        "Alsvin": ["Comfort", "Elite", "Luxury", "Plus"],
        "Eado": ["Comfort", "Elite", "Luxury", "Plus", "XT"],
        "Raeton": ["Comfort", "Elite", "Luxury", "CC", "Plus"],
        "CS15": ["Comfort", "Elite", "Luxury"],
        "CS35": ["Comfort", "Elite", "Luxury", "Plus"],
        "CS55": ["Comfort", "Elite", "Luxury", "Plus", "BlueCore"],
        "CS75": ["Comfort", "Elite", "Luxury", "Plus", "Coupe"],
        "CS95": ["Comfort", "Elite", "Luxury"],
        "Hunter": ["Comfort", "Elite", "Luxury", "Plus"],
        "Oshan": ["X5", "X7", "X7 Plus"],
        "Deepal": ["S07", "L07", "SL03", "G318"],
        "Avatr": ["11", "12"],
    },
    "Chery": {
        "Tiggo 2": ["Comfort", "Elite", "Luxury", "Pro"],
        "Tiggo 3": ["Comfort", "Elite", "Luxury"],
        "Tiggo 4": ["Comfort", "Elite", "Luxury", "Pro"],
        "Tiggo 5": ["Comfort", "Elite", "Luxury"],
        "Tiggo 7": ["Comfort", "Elite", "Luxury", "Pro", "Pro Max"],
        "Tiggo 8": ["Comfort", "Elite", "Luxury", "Pro", "Pro Max", "Pro e+"],
        "Tiggo 8 Pro": ["Comfort", "Elite", "Luxury", "Max", "e+"],
        "Tiggo 9": ["Comfort", "Elite", "Luxury"],
        "Arrizo 5": ["Comfort", "Elite", "Luxury", "Pro", "GT"],
        "Arrizo 6": ["Comfort", "Elite", "Luxury"],
        "Arrizo 8": ["Comfort", "Elite", "Luxury"],
        "Omoda 5": ["Comfort", "Elite", "Luxury", "GT"],
        "Omoda E5": ["Comfort", "Elite", "Luxury"],
        "Jaecoo": ["7", "8"],
        "eQ1": ["Comfort", "Elite"],
        "Fulwin": ["A8", "T9", "T10"],
    },
    "Geely": {
        "Emgrand": ["Comfort", "Elite", "Luxury", "GL", "GT", "L"],
        "Coolray": ["Comfort", "Elite", "Luxury", "N Sport"],
        "Azkarra": ["Comfort", "Elite", "Luxury", "GT"],
        "Okavango": ["Comfort", "Elite", "Luxury", "Urban", "GT"],
        "Tugella": ["Comfort", "Elite", "Luxury", "GT"],
        "Monjaro": ["Comfort", "Elite", "Luxury"],
        "Atlas": ["Comfort", "Elite", "Luxury", "Pro", "Sport"],
        "Preface": ["Comfort", "Elite", "Luxury", "L"],
        "Geometry": ["A", "C", "E", "M6"],
        "Galaxy": ["E5", "E8", "L6", "L7"],
        "Panda": ["Mini", "Knight"],
        "Icon": ["Comfort", "Elite", "Luxury"],
    },
    "Jetour": {
        "X70": ["Comfort", "Elite", "Luxury", "Plus", "Coupe", "M"],
        "X70 Plus": ["Comfort", "Elite", "Luxury", "M", "Sport"],
        "X90": ["Comfort", "Elite", "Luxury", "Plus", "M"],
        "X90 Plus": ["Comfort", "Elite", "Luxury"],
        "Dashing": ["Comfort", "Elite", "Luxury", "i-DM"],
        "T2": ["Comfort", "Elite", "Luxury", "Explorer"],
        "T1": ["Comfort", "Elite", "Luxury"],
        "X-1": ["Comfort", "Elite", "Luxury"],
        "X-2": ["Comfort", "Elite", "Luxury"],
        "X95": ["Comfort", "Elite", "Luxury"],
        "Traveller": ["Comfort", "Elite", "Luxury", "T1", "T2"],
        "Shanhai": ["T1", "T2", "L6", "L9"],
    },
    "BYD": {
        "Han": ["EV", "DM-i", "DM-p", "Premium", "Luxury", "Champion"],
        "Tang": ["EV", "DM-i", "DM-p", "Premium", "Luxury"],
        "Song": ["EV", "DM-i", "DM-p", "Plus", "Pro", "Max", "L"],
        "Song Plus": ["EV", "DM-i", "Premium", "Luxury", "Champion"],
        "Qin": ["EV", "DM-i", "Plus", "Pro", "L"],
        "Yuan": ["EV", "Plus", "Pro", "UP"],
        "Yuan Plus": ["EV", "Premium", "Luxury"],
        "Dolphin": ["Active", "Boost", "Premium", "Knight", "Plus"],
        "Seal": ["Standard", "Premium", "Performance", "4WD", "U"],
        "Sealion": ["EV", "DM-i", "7"],
        "Atto 3": ["Active", "Boost", "Premium"],
        "Destroyer": ["05", "07"],
        "Frigate": ["07"],
        "e2": ["Comfort", "Elite", "Luxury"],
        "e3": ["Comfort", "Elite", "Luxury"],
        "M6": ["Comfort", "Elite", "Luxury"],
        "Shark": ["Comfort", "Elite", "Luxury"],
    },
    "MG": {
        "3": ["Standard", "Excite", "Exclusive", "Trophy", "EV"],
        "5": ["Standard", "Excite", "Exclusive", "EV", "Trophy", "GT"],
        "6": ["Standard", "Excite", "Exclusive", "EV", "Trophy"],
        "ZS": ["Standard", "Excite", "Exclusive", "EV", "Trophy", "Trophy Plus"],
        "HS": ["Standard", "Excite", "Exclusive", "PHEV", "Trophy"],
        "RX5": ["Standard", "Excite", "Exclusive", "Plus", "Max"],
        "RX8": ["Standard", "Excite", "Exclusive"],
        "Marvel R": ["Standard", "Excite", "Exclusive"],
        "Cyberster": ["Standard", "Excite", "Exclusive", "GT"],
        "TF": ["Standard", "Excite", "Exclusive"],
        "ZR": ["Standard", "Excite", "Exclusive"],
        "ZT": ["Standard", "Excite", "Exclusive"],
    },
    "Haval": {
        "H2": ["City", "Lux", "Premium", "Elite"],
        "H6": ["Premium", "Lux", "Ultra", "GT", "HEV", "PHEV", "Sport"],
        "H6 GT": ["Premium", "Lux", "Ultra"],
        "H9": ["Lux", "Ultra", "Premium"],
        "Jolion": ["Premium", "Lux", "Ultra", "HEV"],
        "Dargo": ["Premium", "Lux", "Ultra"],
        "H6S": ["Premium", "Lux", "Ultra"],
        "F7": ["Premium", "Lux", "Ultra", "X"],
        "F7X": ["Premium", "Lux", "Ultra"],
        "Big Dog": ["Premium", "Lux", "Ultra", "Dargo"],
        "Raptor": ["Premium", "Lux", "Ultra"],
        "Xialong": ["Premium", "Lux", "Ultra"],
        "Shenshou": ["Premium", "Lux", "Ultra"],
    },
    "SsangYong": {
        "Tivoli": ["Standard", "Deluxe", "Premium", "XLV", "Grand", "Air"],
        "Korando": ["Standard", "Deluxe", "Premium", "Ultimate", "e-Motion"],
        "Rexton": ["Standard", "Deluxe", "Premium", "Ultimate", "W", "G4"],
        "Musso": ["Standard", "Deluxe", "Premium", "Ultimate", "Grand", "S11", "Q200"],
        "Torres": ["Standard", "Deluxe", "Premium", "Ultimate", "EVX"],
        "Actyon": ["Standard", "Deluxe", "Premium", "Sports"],
        "Kyron": ["Standard", "Deluxe", "Premium"],
        "Rodius": ["Standard", "Deluxe", "Premium"],
        "Chairman": ["Standard", "Deluxe", "Premium"],
    },
    "Mahindra": {
        "Scorpio": ["S3", "S5", "S7", "S9", "S11", "Classic", "N", "Z8L", "Z4", "Z2"],
        "XUV700": ["MX", "AX3", "AX5", "AX7", "AX7 L"],
        "XUV300": ["W4", "W6", "W8", "W8 (O)", "TurboSport"],
        "XUV500": ["W4", "W6", "W8", "W10", "W11", "G AT"],
        "Thar": ["AX", "LX", "LX Hard Top", "Earth Edition", "Roxx"],
        "Bolero": ["EX", "SLE", "SLX", "ZLX", "Neo", "Plus", "Max", "Camper"],
        "KUV100": ["K2", "K4", "K6", "K8"],
        "Marazzo": ["M2", "M4", "M6", "M8"],
        "TUV300": ["T4", "T6", "T8", "T10"],
        "XUV900": ["MX", "AX3", "AX5", "AX7"],
        "Pik-Up": ["Regular", "Flatbed", "Chassis Cab", "Maxx"],
        "Jeeto": ["Standard", "Premium"],
    },
    "Tata": {
        "Safari": ["XE", "XM", "XT", "XZ", "XZ+", "XZ+ Gold", "Dark", "Adventure"],
        "Harrier": ["XE", "XM", "XT", "XZ", "XZ+", "Dark", "Red Dark", "Adventure"],
        "Nexon": ["XE", "XM", "XT", "XZ", "XZ+", "XZ+ (O)", "Dark", "Fearless"],
        "Punch": ["Pure", "Adventure", "Accomplish", "Creative", "CAMO"],
        "Altroz": ["XE", "XM", "XT", "XZ", "XZ+", "XZ+ (O)", "Dark"],
        "Tiago": ["XE", "XM", "XT", "XZ", "XZ+", "Dark", "NRG"],
        "Tigor": ["XE", "XM", "XT", "XZ", "XZ+", "Dark"],
        "Sierra": ["Pure", "Adventure", "Accomplish", "Creative"],
        "Curvv": ["Pure", "Adventure", "Accomplish", "Creative"],
        "Hexa": ["XE", "XM", "XT", "XTA", "XZ", "XZA"],
        "Sumo": ["Gold", "Victa", "Spacio", "CX", "EX"],
        "Indica": ["V2", "eV2", "Vista", "eV2 Xeta"],
    },
}

# ============================================================
# PARAMETROS DE GENERACION
# ============================================================

UBICACIONES_RD = [
    "Santo Domingo", "Santiago", "La Romana", "San Pedro de Macoris",
    "Puerto Plata", "San Cristobal", "La Vega", "Moca", "Barahona",
    "Higuey", "Bani", "Bonao", "San Juan", "Azua", "Monte Plata",
    "Nagua", "Samana", "Montecristi", "Mao", "Dajabon", "Elias Pina",
    "Pedernales", "San Jose de Ocoa", "Cotui", "Jarabacoa", "Constanza",
    "Villa Altagracia", "Villa Gonzalez", "Tamboril", "Licey",
    "San Francisco de Macoris", "Hato Mayor", "El Seibo", "Bayaguana",
    "Sabana Grande de Boya", "Yamasa", "Peralvillo", "Guayubin",
    "Castillo", "Las Matas de Farfan", "Duverge", "Jimani",
]

COLORES = [
    "Blanco", "Negro", "Gris", "Plata", "Azul", "Rojo", "Blanco Perla",
    "Gris Oscuro", "Negro Mate", "Rojo Carmesi", "Azul Marino", "Verde",
    "Amarillo", "Naranja", "Dorado", "Bronce", "Marron", "Beige",
    "Vino", "Burdeos", "Verde Oliva", "Blanco Diamond", "Gris Plata",
    "Azul Metalico", "Rojo Metalico", "Negro Onix", "Gris Titanio",
]

TRANSMISIONES = ["Automatica", "Manual", "CVT", "DCT", "Semi-Automatica"]

COMBUSTIBLES = ["Gasolina", "Diesel", "Gasolina Premium", "Diesel Premium", "Gas Natural", "Electrico", "Hibrido", "Plug-in Hybrid"]

CONDICIONES = ["Usado", "Nuevo", "Usado", "Usado", "Usado"]  # 80% usados

SOURCES = ["supercarros", "carrosrd"]

# Precios base por marca (USD) para vehiculos nuevos ~2023-2024
PRECIOS_BASE_MARCA = {
    "Toyota": (15000, 120000),
    "Honda": (14000, 90000),
    "Hyundai": (12000, 75000),
    "Kia": (11000, 70000),
    "Nissan": (12000, 85000),
    "Ford": (13000, 110000),
    "Chevrolet": (12000, 100000),
    "Jeep": (18000, 130000),
    "Mazda": (14000, 75000),
    "BMW": (40000, 200000),
    "Mercedes-Benz": (45000, 250000),
    "Audi": (35000, 180000),
    "Lexus": (35000, 150000),
    "Volkswagen": (13000, 80000),
    "Subaru": (15000, 70000),
    "Mitsubishi": (10000, 60000),
    "Suzuki": (9000, 45000),
    "Peugeot": (10000, 55000),
    "Renault": (9000, 50000),
    "Dodge": (20000, 120000),
    "Chrysler": (15000, 70000),
    "Cadillac": (40000, 140000),
    "Lincoln": (45000, 130000),
    "Infiniti": (30000, 90000),
    "Acura": (25000, 80000),
    "Genesis": (45000, 110000),
    "Volvo": (40000, 100000),
    "Land Rover": (50000, 250000),
    "Jaguar": (45000, 180000),
    "Porsche": (60000, 350000),
    "Tesla": (35000, 180000),
    "Mini": (25000, 60000),
    "Fiat": (8000, 40000),
    "Ram": (25000, 130000),
    "GMC": (30000, 140000),
    "Great Wall": (12000, 50000),
    "Isuzu": (15000, 70000),
    "Changan": (10000, 45000),
    "Chery": (9000, 40000),
    "Geely": (10000, 45000),
        "Jetour": (12000, 50000),
    "BYD": (20000, 60000),
    "MG": (15000, 50000),
    "Haval": (15000, 55000),
    "SsangYong": (12000, 50000),
    "Mahindra": (15000, 55000),
    "Tata": (12000, 45000),
}

# Años disponibles
AÑOS = list(range(2008, 2027))


def calcular_precio(marca: str, modelo: str, submodelo: str, año: int, condicion: str) -> float:
    """Calcula un precio realista basado en marca, modelo, año y condicion."""
    precio_min, precio_max = PRECIOS_BASE_MARCA.get(marca, (10000, 50000))
    
    # Factor por submodelo (premium cuesta mas)
    palabras_premium = ['limited', 'platinum', 'denali', 'amg', 'm ', 'rs', 'turbo', 'sport', 'gt', 
                        'premium', 'luxury', 'exclusive', 'ultimate', 'high', 'signature', 'advanced',
                        'elite', 'prestige', 'calligraphy', 'overland', 'autobiography', 'sv', 'edition']
    palabras_medio = ['se', 'sel', 'xle', 'ex', 'advance', 'sport', 'gt-line', 'touring', 'limited',
                      'luxury', 'premium', 'preferred', 'plus', 'pro', 'max']
    
    sub_lower = submodelo.lower()
    factor_submodelo = 1.0
    if any(p in sub_lower for p in palabras_premium):
        factor_submodelo = 1.3
    elif any(p in sub_lower for p in palabras_medio):
        factor_submodelo = 1.15
    
    # Factor por año (depreciacion)
    año_actual = 2024
    edad = año_actual - año
    if edad <= 0:
        factor_año = 0.95  # Nuevo
    elif edad <= 2:
        factor_año = 0.85 - (edad * 0.05)
    elif edad <= 5:
        factor_año = 0.75 - ((edad - 2) * 0.06)
    elif edad <= 10:
        factor_año = 0.55 - ((edad - 5) * 0.04)
    else:
        factor_año = 0.35 - ((edad - 10) * 0.02)
    factor_año = max(factor_año, 0.15)
    
    # Precio base aleatorio dentro del rango
    precio_base = random.uniform(precio_min, precio_max)
    
    # Aplicar factores
    precio = precio_base * factor_submodelo * factor_año
    
    # Variacion aleatoria de +/- 15%
    variacion = random.uniform(0.85, 1.15)
    precio *= variacion
    
    # Si es nuevo, precio mas alto
    if condicion == "Nuevo":
        precio *= random.uniform(1.1, 1.25)
    
    return round(precio, 2)


def calcular_kilometraje(año: int, condicion: str) -> int:
    """Calcula un kilometraje realista."""
    if condicion == "Nuevo":
        return random.randint(0, 5000)
    
    año_actual = 2024
    edad = año_actual - año
    km_base = edad * 15000  # 15,000 km por año promedio
    variacion = random.randint(-20000, 30000)
    km = max(5000, km_base + variacion)
    return km


def generar_vehiculos(cantidad: int = 5000) -> list:
    """Genera una lista de vehiculos realistas."""
    vehiculos = []
    id_counter = 1
    
    # Generar proporcionalmente segun popularidad en RD
    marcas_orden = list(MARCAS_MODELOS.keys())
    
    for _ in range(cantidad):
        # Seleccionar marca (con mayor probabilidad para las mas populares)
        marca = random.choice(marcas_orden)
        
        # Seleccionar modelo
        modelos = list(MARCAS_MODELOS[marca].keys())
        modelo = random.choice(modelos)
        
        # Seleccionar submodelo
        submodelos = MARCAS_MODELOS[marca][modelo]
        submodelo = random.choice(submodelos)
        
        # Seleccionar año (mas probabilidad para años recientes)
        pesos_años = [1.0 if a >= 2020 else 0.7 if a >= 2015 else 0.4 for a in AÑOS]
        año = random.choices(AÑOS, weights=pesos_años, k=1)[0]
        
        # Condicion
        condicion = random.choice(CONDICIONES)
        
        # Calcular precio
        precio_usd = calcular_precio(marca, modelo, submodelo, año, condicion)
        
        # Kilometraje
        kilometraje = calcular_kilometraje(año, condicion)
        
        # Otros atributos
        transmision = random.choice(TRANSMISIONES)
        combustible = random.choice(COMBUSTIBLES)
        color = random.choice(COLORES)
        ubicacion = random.choice(UBICACIONES_RD)
        source = random.choice(SOURCES)
        
        vehiculos.append({
            "id": id_counter,
            "source": source,
            "external_id": f"{source}_{id_counter}",
            "marca": marca,
            "modelo": modelo,
            "submodelo": submodelo,
            "año": año,
            "precio_usd": precio_usd,
            "precio_original": precio_usd,
            "moneda_original": "USD",
            "condicion": condicion,
            "kilometraje": kilometraje,
            "transmision": transmision,
            "combustible": combustible,
            "color": color,
            "ubicacion": ubicacion,
            "vendedor": f"Concesionario {random.randint(1, 200)}",
            "telefono": f"809-{random.randint(100, 999)}-{random.randint(1000, 9999)}",
            "imagen_url": f"https://example.com/images/{source}/{marca}_{modelo}_{id_counter}.jpg",
            "url_detalle": f"https://www.{source}.com/vehiculo/{id_counter}",
            "fecha_publicacion": (datetime.now() - timedelta(days=random.randint(1, 365))).isoformat(),
            "activo": True,
        })
        
        id_counter += 1
    
    return vehiculos


def seed_database():
    """Puebla la base de datos con datos realistas."""
    logger.info("Inicializando base de datos...")
    init_db()
    
    db = SessionLocal()
    try:
        # Verificar si ya hay datos
        existing_count = db.query(Vehicle).count()
        if existing_count > 1000:
            logger.info(f"Base de datos ya contiene {existing_count} vehiculos. Omitiendo seed.")
            return
        
        logger.info("Generando vehiculos...")
        vehiculos_data = generar_vehiculos(5000)
        
        logger.info(f"Insertando {len(vehiculos_data)} vehiculos en la base de datos...")
        
        # Insertar en lotes para mejor rendimiento
        batch_size = 500
        for i in range(0, len(vehiculos_data), batch_size):
            batch = vehiculos_data[i:i + batch_size]
            for v_data in batch:
                vehicle = Vehicle(
                    source=v_data["source"],
                    external_id=v_data["external_id"],
                    marca=v_data["marca"],
                    modelo=v_data["modelo"],
                    submodelo=v_data["submodelo"],
                    año=v_data["año"],
                    precio_usd=v_data["precio_usd"],
                    precio_original=v_data["precio_original"],
                    moneda_original=v_data["moneda_original"],
                    condicion=v_data["condicion"],
                    kilometraje=v_data["kilometraje"],
                    transmision=v_data["transmision"],
                    combustible=v_data["combustible"],
                    color=v_data["color"],
                    ubicacion=v_data["ubicacion"],
                    vendedor=v_data["vendedor"],
                    telefono=v_data["telefono"],
                    imagen_url=v_data["imagen_url"],
                    url_detalle=v_data["url_detalle"],
                    fecha_publicacion=datetime.fromisoformat(v_data["fecha_publicacion"]),
                    activo=v_data["activo"],
                )
                db.add(vehicle)
            db.commit()
            logger.info(f"Insertados {min(i + batch_size, len(vehiculos_data))}/{len(vehiculos_data)} vehiculos...")
        
        # Insertar tasa de cambio
        exchange_rate = ExchangeRate(
            tasa_compra=58.9769,
            tasa_venta=59.6897,
            fecha=datetime.now(),
            fuente="BCRD"
        )
        db.add(exchange_rate)
        db.commit()
        
        logger.info(f"Base de datos poblada exitosamente con {len(vehiculos_data)} vehiculos!")
        
        # Estadisticas
        total = db.query(Vehicle).count()
        marcas_count = db.query(Vehicle.marca).distinct().count()
        modelos_count = db.query(Vehicle.modelo).distinct().count()
        años_min = db.query(Vehicle.año).order_by(Vehicle.año).first()[0]
        años_max = db.query(Vehicle.año).order_by(Vehicle.año.desc()).first()[0]
        
        logger.info(f"Estadisticas:")
        logger.info(f"  - Total vehiculos: {total}")
        logger.info(f"  - Marcas: {marcas_count}")
        logger.info(f"  - Modelos: {modelos_count}")
        logger.info(f"  - Rango de años: {años_min} - {años_max}")
        
    except Exception as e:
        logger.error(f"Error poblando base de datos: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
