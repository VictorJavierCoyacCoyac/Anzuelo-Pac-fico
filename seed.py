"""Crea la base de datos y la llena con datos de demostración.

    python3 seed.py           # crea anzuelo.db si no existe
    python3 seed.py --reset   # borra y vuelve a crear los datos de demostración

Los usuarios y contraseñas de aquí son SOLO para desarrollo local (ver README.md).
"""
import json
import os
import sys
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from config import BASE_DIR, Config
from db import conectar, init_db
from servicios import slugify

HOY = datetime.now()
ANIO = HOY.year

# ------------------------------------------------------------------ catálogo

CATEGORIAS = [
    ("Anzuelos", "anzuelos"), ("Señuelos", "senuelos"), ("Cañas", "canas"),
    ("Carretes", "carretes"), ("Líneas", "lineas"), ("Accesorios", "accesorios"),
    ("Kits", "kits"),
]


def P(cat, sku, nombre, precio, final, minimo, agua, material, tamano, peso, desc, dibujo, destacado=0):
    return dict(cat=cat, sku=sku, nombre=nombre, precio=precio, final=final, minimo=minimo,
                agua=agua, material=material, tamano=tamano, peso=peso, desc=desc,
                dibujo=dibujo, destacado=destacado)


# `final` = existencias que deben quedar DESPUÉS de los pedidos de ejemplo.
PRODUCTOS = [
    # Anzuelos del laboratorio (clases A–F) + surtido
    P("anzuelos", "ANZ-CIR-40", "Anzuelo circular 4/0 para carnada viva (paq. 10)", 95, 34, 10, "salada",
      "Acero alto carbono negro", "4/0", 14,
      "Anzuelo circular de punta curvada hacia adentro. Se clava solo en la comisura de la boca, "
      "por lo que lastima menos al pez y casi no se zafa. Ideal para carnada viva.", ("anzuelo", "circular"), 1),
    P("anzuelos", "ANZ-J-20", "Anzuelo tipo J 2/0 (paq. 15)", 55, 48, 10, "ambas",
      "Acero alto carbono bronceado", "2/0", 12,
      "El clásico anzuelo en forma de J: versátil, económico y fácil de encarnar con camarón o sardina.",
      ("anzuelo", "j")),
    P("anzuelos", "ANZ-TRI-2", "Anzuelo triple #2 para señuelo (paq. 6)", 120, 22, 8, "salada",
      "Acero forjado niquelado", "#2", 9,
      "Anzuelo triple (treble) de repuesto para cucharillas, poppers y minnows. Tres puntas para "
      "asegurar el ataque de peces rápidos.", ("anzuelo", "triple"), 1),
    P("anzuelos", "ANZ-OCT-60", "Anzuelo Octopus 6/0 (paq. 8)", 145, 2, 10, "salada",
      "Acero alto carbono", "6/0", 22,
      "Anzuelo de vástago corto y ojo inclinado. Muy resistente, ideal para pesca de altura con "
      "carnada entera o pulpo.", ("anzuelo", "octopus")),
    P("anzuelos", "ANZ-KAH-10", "Anzuelo Kahle 1/0 (paq. 12)", 75, 26, 8, "ambas",
      "Acero alto carbono rojo", "1/0", 10,
      "Curva amplia en forma de media luna que mantiene viva la carnada y engancha bien en peces "
      "que muerden con cautela.", ("anzuelo", "kahle")),
    P("anzuelos", "ANZ-ABE-6", "Anzuelo Aberdeen #6 fino (paq. 20)", 45, 60, 15, "ambas",
      "Alambre fino de acero dorado", "#6", 4,
      "Vástago largo de alambre fino: perfecto para peces de boca chica como mojarra y lisa.",
      ("anzuelo", "aberdeen")),
    P("anzuelos", "ANZ-SUR-100", "Surtido de anzuelos 100 piezas", 180, 18, 5, "ambas",
      "Acero alto carbono", "#8 a 2/0", 85,
      "Caja con 100 anzuelos de 6 tamaños para tener siempre el adecuado.", ("surtido",)),
    # Señuelos
    P("senuelos", "SEN-CUC-28", "Cucharilla plateada 28 g", 90, 30, 8, "salada", "Latón cromado", "7 cm", 28,
      "Cucharilla ondulante que imita una sardina herida. Lánzala y recógela rápido para sierra.",
      ("senuelo", "cucharilla", "#C9D1D6")),
    P("senuelos", "SEN-POP-12", "Popper de superficie 12 cm", 210, 2, 5, "salada", "ABS con anzuelos triples", "12 cm", 32,
      "Su boca cóncava salpica y hace ruido en la superficie: dorado y pez gallo no se resisten.",
      ("senuelo", "popper", "#E8684A"), 1),
    P("senuelos", "SEN-MIN-9", "Minnow de media agua 9 cm", 180, 16, 6, "ambas", "ABS con babero", "9 cm", 14,
      "Pececillo artificial con babero que nada a 1–2 m de profundidad. Excelente para róbalo en esteros.",
      ("senuelo", "minnow", "#20A4B4")),
    P("senuelos", "SEN-JIG-60", "Jig metálico 60 g", 160, 20, 6, "salada", "Plomo pintado holográfico", "11 cm", 60,
      "Jig vertical para trabajar a media agua o fondo. Muy efectivo con jurel y atún.",
      ("senuelo", "jig", "#3A6EA5")),
    P("senuelos", "SEN-PLU-DOR", "Pluma de arrastre para dorado", 250, 0, 4, "salada", "Cabeza de resina y faldón de vinil", "18 cm", 40,
      "Señuelo de trolling con faldón verde-amarillo, el favorito para dorado frente a Mazatlán.",
      ("senuelo", "pluma", "#3FAE5A")),
    P("senuelos", "SEN-VIN-10", "Vinil tipo camarón 10 cm (paq. 5)", 120, 25, 6, "ambas", "Vinil suave", "10 cm", 20,
      "Camarón de vinil con olor. Úsalo con cabeza plomada para corvina y róbalo.",
      ("senuelo", "vinil", "#E8A87C")),
    P("senuelos", "SEN-TRA-20", "Señuelo de arrastre para atún 20 cm", 350, 9, 3, "salada", "Resina y faldón doble", "20 cm", 65,
      "Cabeza de bala con faldón doble para arrastre a 7–9 nudos.", ("senuelo", "arrastre", "#1F3A68")),
    # Cañas
    P("canas", "CAN-SPN-21", "Caña spinning 2.1 m acción media", 650, 14, 4, "ambas", "Fibra de vidrio", "2.1 m", 180,
      "Caña todo terreno para muelle, estero y lancha. Buena para empezar.", ("cana", "#0B4F6C", 0.75), 1),
    P("canas", "CAN-SRF-36", "Caña de surf 3.6 m", 1450, 7, 3, "salada", "Grafito compuesto", "3.6 m", 360,
      "Caña larga para lanzar desde la playa de Altata o Las Glorias.", ("cana", "#20A4B4", 0.95)),
    P("canas", "CAN-TRL-18", "Caña de trolling 1.8 m 30–50 lb", 2800, 4, 2, "salada", "Fibra de vidrio sólida", "1.8 m", 620,
      "Caña robusta para arrastre de dorado y atún, con portacaña de aluminio.", ("cana", "#1B2631", 0.65)),
    P("canas", "CAN-TEL-24", "Caña telescópica de viaje 2.4 m", 890, 9, 3, "ambas", "Grafito", "2.4 m (cerrada 60 cm)", 210,
      "Se cierra a 60 cm: cabe en la mochila o en la cajuela.", ("cana", "#E8684A", 0.8)),
    # Carretes
    P("carretes", "CAR-SPN-3000", "Carrete spinning 3000", 550, 15, 4, "ambas", "Grafito, 5 rodamientos", "3000", 260,
      "Carrete ligero y suave, ideal para líneas de 10 a 20 lb.", ("carrete", "#0B4F6C"), 1),
    P("carretes", "CAR-SPN-5000", "Carrete spinning 5000 sellado", 1350, 8, 3, "salada", "Aluminio sellado", "5000", 390,
      "Cuerpo sellado contra el salitre y freno de 12 kg.", ("carrete", "#20A4B4")),
    P("carretes", "CAR-TAM-30", "Carrete de tambor 30", 3200, 3, 2, "salada", "Aluminio anodizado", "30", 820,
      "Carrete convencional de dos velocidades para pesca de altura.", ("carrete", "#1B2631")),
    P("carretes", "CAR-BAI-150", "Carrete baitcasting de perfil bajo", 1890, 6, 2, "ambas", "Aluminio", "150", 210,
      "Precisión en el lance para pescar róbalo entre manglares.", ("carrete", "#E8684A")),
    # Líneas
    P("lineas", "LIN-MON-15", "Monofilamento 15 lb, 300 m", 120, 35, 8, "ambas", "Nylon", "0.30 mm", 70,
      "Línea transparente y suave para mojarra, lisa y botete.", ("linea", "#9FD8DF", "15 lb")),
    P("lineas", "LIN-MON-30", "Monofilamento 30 lb, 300 m", 160, 28, 8, "salada", "Nylon", "0.45 mm", 110,
      "Resistencia media para pargo, corvina y róbalo.", ("linea", "#20A4B4", "30 lb")),
    P("lineas", "LIN-MON-50", "Monofilamento 50 lb, 300 m", 210, 0, 6, "salada", "Nylon de alta resistencia", "0.60 mm", 160,
      "Para huachinango de fondo y pez gallo.", ("linea", "#0B4F6C", "50 lb")),
    P("lineas", "LIN-TRE-30", "Trenzada 30 lb, 150 m", 320, 12, 5, "ambas", "PE 8 hilos", "0.26 mm", 40,
      "Sin elasticidad: sientes cada pique. Excelente para róbalo con señuelo.", ("linea", "#3FAE5A", "30 lb")),
    P("lineas", "LIN-TRE-50", "Trenzada 50 lb, 300 m", 480, 3, 8, "salada", "PE 8 hilos", "0.37 mm", 85,
      "Trenzada fuerte para dorado, jurel y atún.", ("linea", "#E8684A", "50 lb")),
    P("lineas", "LIN-ACE-30", "Líder de acero 30 lb (paq. 10)", 140, 24, 6, "salada", "Acero inoxidable recubierto", "30 cm", 30,
      "Evita que los dientes de la sierra corten tu línea.", ("linea", "#8E9AA3", "acero")),
    # Accesorios: plomadas, flotadores y equipo
    P("accesorios", "PLO-OLI-1", "Plomada de oliva 1 oz (paq. 6)", 65, 0, 10, "ambas", "Plomo", "1 oz", 170,
      "Plomada corrediza para pescar a fondo con carnada.", ("plomada", "oliva")),
    P("accesorios", "PLO-OLI-2", "Plomada de oliva 2 oz (paq. 4)", 70, 22, 8, "ambas", "Plomo", "2 oz", 230,
      "Más peso para corriente fuerte o mayor profundidad.", ("plomada", "oliva2")),
    P("accesorios", "PLO-PIR-4", "Plomada pirámide 4 oz (paq. 3)", 85, 16, 5, "salada", "Plomo", "4 oz", 340,
      "Se clava en la arena y aguanta la corriente: para fondo profundo y surf.", ("plomada", "piramide")),
    P("accesorios", "PLO-TRO-4", "Plomo de trolling 4 oz", 110, 14, 5, "salada", "Plomo con quilla", "4 oz", 113,
      "Lleva el señuelo de arrastre a la profundidad correcta.", ("plomada", "trolling")),
    P("accesorios", "FLO-ESP-S", "Flotador de espuma chico (paq. 5)", 50, 40, 10, "ambas", "Espuma EVA", "3 cm", 15,
      "Flotador sensible para mojarra y lisa a media agua.", ("flotador", "#E8684A")),
    P("accesorios", "FLO-BAL-M", "Flotador de balsa mediano (paq. 3)", 75, 21, 6, "ambas", "Madera de balsa", "6 cm", 24,
      "Sostiene carnada viva a media agua para róbalo, sierra y pez gallo.", ("flotador", "#F2C53D")),
    P("accesorios", "ACC-HIE-25", "Hielera 25 L", 780, 1, 3, "ambas", "Polietileno con aislante", "25 L", 3200,
      "Conserva el hielo hasta 24 h; asiento reforzado.", ("hielera",), 1),
    P("accesorios", "ACC-CHA-ADU", "Chaleco salvavidas para adulto", 690, 0, 3, "ambas", "Nylon y espuma", "Unitalla", 600,
      "Chaleco tipo III con bolsas para accesorios. La seguridad primero.", ("chaleco",)),
    P("accesorios", "ACC-PIN-18", "Pinzas de acero inoxidable 18 cm", 230, 19, 5, "ambas", "Acero inoxidable", "18 cm", 140,
      "Para sacar anzuelos, cortar línea y abrir argollas.", ("pinzas",)),
    P("accesorios", "ACC-CAJ-3", "Caja organizadora de 3 bandejas", 190, 11, 4, "ambas", "Polipropileno", "35 × 20 cm", 650,
      "Bandejas desmontables para anzuelos, plomadas y señuelos.", ("caja",)),
    # Kits de tienda
    P("kits", "KIT-MUE-01", "Kit pesca de muelle para principiante", 899, 8, 3, "ambas",
      "Caña, carrete, línea y accesorios", "Completo", 950,
      "Todo para tu primera salida: caña 1.8 m, carrete con línea, anzuelos, plomadas y flotadores.",
      ("kit", "muelle")),
    P("kits", "KIT-SRF-01", "Kit surfcasting Altata", 2450, 5, 2, "salada",
      "Caña de surf, carrete 5000 y accesorios", "Completo", 1400,
      "Combo para pescar desde la playa: caña de 3.6 m, carrete sellado, línea y pirámides.",
      ("kit", "surf")),
]

PECES = [
    # slug, nombre, científico, ancho_px, descripción
    ("pargo-lunarejo", "Pargo lunarejo", "Lutjanus guttatus", 150,
     "Pargo rosado con un lunar negro en el costado. Vive en arrecifes rocosos cerca de la costa."),
    ("huachinango", "Huachinango", "Lutjanus peru", 160,
     "Pargo rojo de aguas profundas; muy apreciado en la cocina sinaloense."),
    ("robalo", "Róbalo", "Centropomus viridis", 170,
     "Depredador de esteros y desembocaduras; reconocible por su línea lateral negra."),
    ("corvina", "Corvina", "Cynoscion xanthulus", 160,
     "Pez de fondos arenosos y bahías; muerde bien con camarón."),
    ("sierra", "Sierra", "Scomberomorus sierra", 180,
     "Pez veloz con dientes afilados y manchas amarillas; ataca señuelos brillantes."),
    ("dorado", "Dorado", "Coryphaena hippurus", 190,
     "Pez de altura verde y amarillo, famoso por sus saltos."),
    ("jurel", "Jurel", "Caranx caninus", 160,
     "Pez de cardumen muy fuerte; pelea hasta el final."),
    ("pez-gallo", "Pez gallo", "Nematistius pectoralis", 170,
     "Inconfundible por su cresta de espinas largas; se pesca en playas arenosas."),
    ("atun-aleta-amarilla", "Atún aleta amarilla", "Thunnus albacares", 200,
     "Pez de altura potente, con aletas y pínulas amarillas."),
    ("mojarra", "Mojarra", "Diapterus peruvianus", 110,
     "Pez pequeño y plateado de esteros; ideal para quien empieza."),
    ("lisa", "Lisa", "Mugil cephalus", 140,
     "Pez de cardumen de aguas someras; muerde con delicadeza."),
    ("botete", "Botete", "Sphoeroides annulatus", 110,
     "Pez globo de fondo arenoso; se infla cuando se siente amenazado. ¡No es comestible sin preparación experta!"),
]

# Anzuelo (SKU) → [(pez, nivel, motivo)]
RELACIONES = {
    "ANZ-CIR-40": [
        ("pargo-lunarejo", 3, "El circular engancha en la comisura y aguanta la mordida fuerte del pargo con carnada viva."),
        ("huachinango", 3, "En el fondo profundo el huachinango traga la carnada; el circular lo clava sin tirón y no se zafa."),
        ("robalo", 2, "Con sardina viva funciona bien, aunque el róbalo a veces escupe la carnada antes de clavarse."),
        ("pez-gallo", 2, "Con lisa viva atrae al pez gallo; la punta curva evita que se suelte en sus saltos."),
    ],
    "ANZ-J-20": [
        ("corvina", 3, "Encarnado con camarón, el J 2/0 tiene el tamaño justo para la boca de la corvina."),
        ("robalo", 2, "Sirve con camarón vivo en esteros, aunque requiere tirón rápido para clavarlo."),
        ("mojarra", 1, "Es grande para la mojarra: solo pican las más grandes."),
        ("botete", 2, "El botete muerde todo lo que huele a camarón; el J aguanta sus dientes mejor que un anzuelo fino."),
    ],
    "ANZ-TRI-2": [
        ("sierra", 3, "La sierra ataca de lado a gran velocidad; tres puntas aseguran que alguna se clave."),
        ("jurel", 3, "El jurel golpea fuerte la cucharilla y el triple lo engancha al primer ataque."),
        ("robalo", 2, "En minnows funciona bien con róbalo, aunque se atora en raíces de mangle."),
        ("dorado", 1, "El dorado puede romperlo en el salto; mejor usar un anzuelo sencillo grande."),
    ],
    "ANZ-OCT-60": [
        ("dorado", 3, "Fuerte y de ojo inclinado: ideal para carnada entera al garete con dorado."),
        ("atun-aleta-amarilla", 3, "Aguanta las corridas largas del atún sin abrirse."),
        ("jurel", 2, "Funciona con jureles grandes en carnada viva."),
    ],
    "ANZ-KAH-10": [
        ("robalo", 3, "Su curva amplia mantiene vivo el camarón y el róbalo lo toma con confianza."),
        ("corvina", 2, "Buena opción con camarón en fondos arenosos."),
        ("pargo-lunarejo", 2, "Atrapa pargos medianos en arrecife con carnada viva."),
    ],
    "ANZ-ABE-6": [
        ("mojarra", 3, "Alambre fino y vástago largo: entra en la boca chica de la mojarra y se saca fácil."),
        ("lisa", 2, "Con masa o pan, la lisa lo toma con delicadeza."),
        ("botete", 1, "El botete puede morder el alambre fino y cortarlo."),
    ],
}

# Kits por especie: [(rol, sku, alternativa_sku_o_None)]
KITS = {
    "pargo-lunarejo": [("anzuelo", "ANZ-CIR-40", None), ("linea", "LIN-MON-30", None), ("plomada", "PLO-OLI-1", "PLO-OLI-2")],
    "huachinango": [("anzuelo", "ANZ-CIR-40", None), ("linea", "LIN-MON-50", "LIN-TRE-50"), ("plomada", "PLO-PIR-4", None)],
    "robalo": [("anzuelo", "ANZ-KAH-10", None), ("linea", "LIN-TRE-30", "LIN-MON-30"), ("plomada", "FLO-BAL-M", None),
               ("senuelo", "SEN-MIN-9", "SEN-VIN-10")],
    "corvina": [("anzuelo", "ANZ-J-20", None), ("linea", "LIN-MON-30", None), ("plomada", "PLO-OLI-1", "PLO-OLI-2")],
    "sierra": [("anzuelo", "ANZ-TRI-2", None), ("linea", "LIN-ACE-30", None), ("plomada", "FLO-BAL-M", None),
               ("senuelo", "SEN-CUC-28", None)],
    "dorado": [("anzuelo", "ANZ-OCT-60", None), ("linea", "LIN-TRE-50", None), ("plomada", "PLO-TRO-4", None),
               ("senuelo", "SEN-PLU-DOR", None)],
    "jurel": [("anzuelo", "ANZ-TRI-2", None), ("linea", "LIN-TRE-50", None), ("plomada", "PLO-TRO-4", None),
              ("senuelo", "SEN-JIG-60", None)],
    "pez-gallo": [("anzuelo", "ANZ-CIR-40", None), ("linea", "LIN-MON-50", "LIN-TRE-50"), ("plomada", "FLO-BAL-M", None)],
    "atun-aleta-amarilla": [("anzuelo", "ANZ-OCT-60", None), ("linea", "LIN-TRE-50", None), ("plomada", "PLO-TRO-4", None),
                            ("senuelo", "SEN-TRA-20", "SEN-JIG-60")],
    "mojarra": [("anzuelo", "ANZ-ABE-6", None), ("linea", "LIN-MON-15", None), ("plomada", "FLO-ESP-S", None)],
    "lisa": [("anzuelo", "ANZ-ABE-6", None), ("linea", "LIN-MON-15", None), ("plomada", "FLO-ESP-S", None)],
    "botete": [("anzuelo", "ANZ-J-20", None), ("linea", "LIN-MON-15", None), ("plomada", "PLO-OLI-1", "PLO-OLI-2")],
}

# Temporadas (sección 7A.2): (meses de temporada, meses de temporada alta). None = todo el año.
TEMPORADAS = {
    "pargo-lunarejo": ((4, 10), (6, 9)),
    "huachinango": (None, (11, 3)),
    "robalo": ((5, 10), (7, 9)),
    "corvina": ((2, 6), (3, 5)),
    "sierra": ((11, 4), (12, 2)),
    "dorado": ((6, 11), (7, 10)),
    "jurel": (None, (3, 6)),
    "pez-gallo": ((4, 8), (5, 7)),
    "atun-aleta-amarilla": ((6, 11), (8, 10)),
    "mojarra": (None, None),
    "lisa": ((11, 2), (12, 1)),
    "botete": (None, (3, 5)),
}


def meses_en(rango):
    """(inicio, fin) inclusivo, admite rangos que cruzan el año (nov–abr)."""
    if rango is None:
        return set(range(1, 13))
    a, b = rango
    if a <= b:
        return set(range(a, b + 1))
    return set(range(a, 13)) | set(range(1, b + 1))


def intensidad(slug, mes):
    temporada, alta = TEMPORADAS[slug]
    if alta and mes in meses_en(alta):
        return 3
    if mes in meses_en(temporada):
        # todo el año con temporada alta definida: fuera de ella es "baja"
        return 1 if (temporada is None and alta) else 2
    return 0


USUARIOS = [
    # nombre, email, contraseña (solo desarrollo local), teléfono, rol
    ("Administración Anzuelo", "admin@anzuelopacifico.test", "Admin2026!", "6670000000", "admin"),
    ("Daniela Ríos", "cliente@anzuelopacifico.test", "Cliente2026!", "6671234567", "cliente"),
    ("María López", "maria@anzuelopacifico.test", "Cliente2026!", "6699876543", "cliente"),
    ("José Inzunza", "jose@anzuelopacifico.test", "Cliente2026!", "6672223344", "cliente"),
    ("Luis Félix", "luis@anzuelopacifico.test", "Cliente2026!", "6727778899", "cliente"),
]

DIRECCIONES = {
    "cliente@anzuelopacifico.test": ("Av. Álvaro Obregón 1450", "Centro", "Culiacán", "Sinaloa", "80000",
                                     "Casa azul con portón blanco"),
    "maria@anzuelopacifico.test": ("Av. del Mar 2200", "Telleria", "Mazatlán", "Sinaloa", "82017", None),
    "jose@anzuelopacifico.test": ("Calle Río Culiacán 88", "Las Quintas", "Culiacán", "Sinaloa", "80060", None),
    "luis@anzuelopacifico.test": ("Calle Hidalgo 17", "Centro", "Navolato", "Sinaloa", "80370", "Frente a la plaza"),
}

# Pedidos de ejemplo. items: (sku, cantidad, kit_pez_slug_o_None)
PEDIDOS = [
    dict(email="cliente@anzuelopacifico.test", dias=40, horas=11, entrega="domicilio", metodo="tarjeta",
         cupon="PRIMERAPESCA",
         items=[("CAN-SPN-21", 1, None), ("CAR-SPN-3000", 1, None), ("LIN-MON-30", 1, None)],
         estados=["Pagado", "En preparación", "Enviado", "Entregado"], guia="ESTAF-772031445"),
    dict(email="maria@anzuelopacifico.test", dias=20, horas=17, entrega="domicilio", metodo="oxxo",
         items=[("ANZ-TRI-2", 1, "jurel"), ("LIN-TRE-50", 1, "jurel"), ("PLO-TRO-4", 1, "jurel"),
                ("SEN-JIG-60", 1, "jurel")],
         estados=["Pendiente de pago", "Pagado", "En preparación", "Enviado"], guia="PAQ-MZT-552918"),
    dict(email="jose@anzuelopacifico.test", dias=10, horas=9, entrega="domicilio", metodo="spei",
         items=[("ACC-HIE-25", 1, None), ("ACC-PIN-18", 1, None)],
         estados=["Pendiente de pago", "Cancelado"]),
    dict(email="cliente@anzuelopacifico.test", dias=3, horas=13, entrega="tienda", metodo="tarjeta",
         items=[("ANZ-CIR-40", 1, "pargo-lunarejo"), ("LIN-MON-30", 1, "pargo-lunarejo"),
                ("PLO-OLI-2", 1, "pargo-lunarejo"), ("SEN-POP-12", 1, None)],
         estados=["Pagado", "En preparación"]),
    dict(email="luis@anzuelopacifico.test", dias=0, horas=-3, entrega="domicilio", metodo="tarjeta",
         items=[("ANZ-SUR-100", 2, None), ("ACC-PIN-18", 1, None), ("ACC-CAJ-3", 1, None)],
         estados=["Pagado"]),
    dict(email="maria@anzuelopacifico.test", dias=0, horas=-1, entrega="domicilio", metodo="oxxo",
         items=[("ANZ-KAH-10", 2, None), ("SEN-VIN-10", 1, None), ("SEN-MIN-9", 1, None)],
         estados=["Pendiente de pago"]),
]

AVISOS_PENDIENTES = [
    ("cliente@anzuelopacifico.test", "SEN-PLU-DOR"), ("maria@anzuelopacifico.test", "SEN-PLU-DOR"),
    ("jose@anzuelopacifico.test", "LIN-MON-50"), ("maria@anzuelopacifico.test", "ACC-CHA-ADU"),
]


# --------------------------------------------------------------- utilidades

def momento(dias, horas=0):
    if dias == 0 and horas < 0:
        t = HOY + timedelta(hours=horas)
        if t.date() != HOY.date():       # muy temprano en el día: que siga siendo "hoy"
            t = HOY.replace(hour=0, minute=5, second=0)
    else:
        t = (HOY - timedelta(days=dias)).replace(hour=max(0, horas) % 24, minute=15, second=0)
    return t.strftime("%Y-%m-%d %H:%M:%S")


def mas(texto, horas):
    t = datetime.strptime(texto, "%Y-%m-%d %H:%M:%S") + timedelta(hours=horas)
    return t.strftime("%Y-%m-%d %H:%M:%S")


def r2(x):
    return round(x + 1e-9, 2)


def imagen_producto(sku):
    return "img/productos/{}.svg".format(sku.lower())


def cargar_fotos():
    """Fotos reales elegidas para cada SKU (static/img/fotos/fotos.json) con su crédito.

    Formato: {"SKU": [{"archivo": "...", "alt": "...", "autor": "...", "licencia": "...",
    "fuente": "https://commons.wikimedia.org/..."}, ...]}. La primera es la principal.
    Si un SKU no aparece, el producto conserva su ilustración SVG.
    """
    ruta = os.path.join(BASE_DIR, "static", "img", "fotos", "fotos.json")
    if not os.path.isfile(ruta):
        return {}
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    carpeta = os.path.dirname(ruta)
    return {sku: [x for x in fotos if os.path.isfile(os.path.join(carpeta, x["archivo"]))]
            for sku, fotos in datos.items()}


def sincronizar_fotos(con):
    """Carga en producto_imagenes las fotos de fotos.json de cada producto que aún no tenga galería.

    Si el producto sigue con su ilustración original, la primera foto pasa a ser la principal.
    No toca productos con galería ni imágenes elegidas desde el panel. Devuelve cuántos actualizó.
    """
    n = 0
    for sku, lista in cargar_fotos().items():
        p = con.execute("SELECT id, nombre, imagen FROM productos WHERE sku = ?", (sku,)).fetchone()
        if not p or not lista:
            continue
        if con.execute("SELECT 1 FROM producto_imagenes WHERE producto_id = ?", (p["id"],)).fetchone():
            continue
        for orden, x in enumerate(lista):
            con.execute("""INSERT INTO producto_imagenes (producto_id, ruta, orden, alt, autor, licencia, fuente_url)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (p["id"], "img/fotos/" + x["archivo"], orden, x.get("alt") or p["nombre"],
                         x.get("autor"), x.get("licencia"), x.get("fuente")))
        if p["imagen"] in (None, imagen_producto(sku)):
            con.execute("UPDATE productos SET imagen = ? WHERE id = ?", ("img/fotos/" + lista[0]["archivo"], p["id"]))
        n += 1
    return n


# --------------------------------------------------------------------- seed

def sembrar(con):
    cur = con.cursor()
    cfg = Config
    con.execute("BEGIN")

    # usuarios
    uid = {}
    for nombre, email, pw, tel, rol in USUARIOS:
        uid[email] = cur.execute(
            "INSERT INTO usuarios (nombre, email, password_hash, telefono, rol, creado_en) VALUES (?, ?, ?, ?, ?, ?)",
            (nombre, email, generate_password_hash(pw, method="pbkdf2:sha256:600000"), tel, rol,
             momento(90))).lastrowid
    admin = uid["admin@anzuelopacifico.test"]
    dir_id = {}
    for email, d in DIRECCIONES.items():
        dir_id[email] = cur.execute(
            """INSERT INTO direcciones (usuario_id, calle, colonia, ciudad, estado, cp, referencias, predeterminada)
               VALUES (?, ?, ?, ?, ?, ?, ?, 1)""", (uid[email],) + d).lastrowid

    # categorías
    cat_id = {}
    for nombre, slug in CATEGORIAS:
        cat_id[slug] = cur.execute("INSERT INTO categorias (nombre, slug, icono) VALUES (?, ?, ?)",
                                   (nombre, slug, "img/categorias/{}.svg".format(slug))).lastrowid

    # vendido por producto en pedidos no cancelados → existencias iniciales
    vendido = {}
    for ped in PEDIDOS:
        if "Cancelado" in ped["estados"]:
            continue
        for sku, cant, _k in ped["items"]:
            vendido[sku] = vendido.get(sku, 0) + cant

    prod = {}
    stock = {}
    for i, p in enumerate(PRODUCTOS):
        inicial = p["final"] + vendido.get(p["sku"], 0)
        creado = momento(120 - i * 2)
        pid = cur.execute(
            """INSERT INTO productos (categoria_id, sku, nombre, slug, descripcion, precio, existencias,
                   stock_minimo, imagen, tipo_agua, material, tamano, peso_g, destacado, activo, creado_en)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
            (cat_id[p["cat"]], p["sku"], p["nombre"], slugify(p["nombre"]), p["desc"], p["precio"], inicial,
             p["minimo"], imagen_producto(p["sku"]), p["agua"], p["material"], p["tamano"], p["peso"],
             p["destacado"], creado)).lastrowid
        prod[p["sku"]] = {"id": pid, "precio": p["precio"], "nombre": p["nombre"], "slug": slugify(p["nombre"])}
        stock[p["sku"]] = inicial
        if inicial:
            cur.execute("""INSERT INTO movimientos_inventario (producto_id, tipo, cantidad, existencia_resultante,
                               motivo, usuario_id, creado_en) VALUES (?, 'entrada', ?, ?, 'Inventario inicial', ?, ?)""",
                        (pid, inicial, inicial, admin, momento(60)))

    sincronizar_fotos(con)                 # galería de fotos (static/img/fotos/fotos.json)

    # peces, relaciones y temporadas
    pez_id = {}
    for slug, nombre, cient, ancho, desc in PECES:
        pez_id[slug] = cur.execute(
            """INSERT INTO peces (nombre, slug, nombre_cientifico, descripcion, carpeta_frames, ancho_px)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (nombre, slug, cient, desc, "img/peces/" + slug, ancho)).lastrowid
        for mes in range(1, 13):
            cur.execute("INSERT INTO temporadas (pez_id, mes, intensidad) VALUES (?, ?, ?)",
                        (pez_id[slug], mes, intensidad(slug, mes)))
    for sku, lista in RELACIONES.items():
        for slug, nivel, motivo in lista:
            cur.execute("INSERT INTO anzuelo_pez (producto_id, pez_id, nivel, motivo) VALUES (?, ?, ?, ?)",
                        (prod[sku]["id"], pez_id[slug], nivel, motivo))

    # kits
    kit_id = {}
    nombres = {slug: nombre for slug, nombre, _c, _a, _d in PECES}
    for slug, piezas in KITS.items():
        kit_id[slug] = cur.execute("INSERT INTO kits_pez (pez_id, nombre, descuento_pct, activo) VALUES (?, ?, 10, 1)",
                                   (pez_id[slug], "Equipo para " + nombres[slug])).lastrowid
        for orden, (rol, sku, alt) in enumerate(piezas):
            comp = cur.execute("""INSERT INTO kit_componentes (kit_id, producto_id, rol, cantidad, orden)
                                  VALUES (?, ?, ?, 1, ?)""", (kit_id[slug], prod[sku]["id"], rol, orden)).lastrowid
            if alt:
                cur.execute("""INSERT INTO kit_componentes (kit_id, producto_id, rol, cantidad, orden, alternativa_de)
                               VALUES (?, ?, ?, 1, ?, ?)""", (kit_id[slug], prod[alt]["id"], rol, orden, comp))

    # cupones
    cupon_id = {}
    for c in [
        ("PRIMERAPESCA", "15 % de descuento en tu primera compra (mínimo $300).", "porcentaje", 15, 300,
         "{}-01-01".format(ANIO), "{}-12-31".format(ANIO + 1), None, 1, 1, 1),
        ("TEMPORADADORADO", "10 % durante la temporada de dorado (junio a noviembre).", "porcentaje", 10, 0,
         "{}-06-01".format(ANIO), "{}-11-30".format(ANIO), None, 3, 0, 0),
        ("ENVIOGRATIS", "$99 de descuento: tu envío te sale gratis (mínimo $500).", "monto", 99, 500,
         "{}-01-01".format(ANIO), "{}-12-31".format(ANIO + 1), 500, 2, 0, 0),
    ]:
        cupon_id[c[0]] = cur.execute(
            """INSERT INTO cupones (codigo, descripcion, tipo, valor, compra_minima, inicio, fin, usos_maximos,
                   usos_por_cliente, solo_primera_compra, destacado, activo)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""", c[:9] + (c[9], c[10])).lastrowid
    cupones = {r["codigo"]: r for r in con.execute("SELECT * FROM cupones")}

    # pedidos de ejemplo (con su historial y movimientos)
    for ped in PEDIDOS:
        email = ped["email"]
        creado = momento(ped["dias"], ped["horas"])
        lineas = []
        for sku, cant, kit in ped["items"]:
            sub = r2(prod[sku]["precio"] * cant)
            lineas.append([sku, cant, kit, sub, 0.0])
        for kit in {l[2] for l in lineas if l[2]}:
            piezas = [l for l in lineas if l[2] == kit]
            if len(piezas) >= 2:
                for l in piezas:
                    l[4] = r2(l[3] * 0.10)
        subtotal = r2(sum(l[3] for l in lineas))
        desc_kit = r2(sum(l[4] for l in lineas))
        base = r2(subtotal - desc_kit)
        desc_cupon, cupon = 0.0, None
        if ped.get("cupon"):
            cupon = cupones[ped["cupon"]]
            desc_cupon = r2(base * cupon["valor"] / 100) if cupon["tipo"] == "porcentaje" else min(cupon["valor"], base)
        gravable = r2(base - desc_cupon)
        iva = r2(gravable * cfg.IVA)
        ciudad = DIRECCIONES[email][2]
        if ped["entrega"] == "tienda":
            envio = 0.0
        elif ciudad == "Culiacán" and gravable >= cfg.ENVIO_GRATIS_DESDE:
            envio = 0.0
        else:
            envio = cfg.COSTO_ENVIO
        total = r2(gravable + iva + envio)
        estado_final = ped["estados"][-1]
        pid = cur.execute(
            """INSERT INTO pedidos (folio, usuario_id, direccion_id, tipo_entrega, estado, subtotal, descuento_kit,
                   descuento_cupon, cupon_id, iva, envio, total, guia_envio, creado_en, actualizado_en)
               VALUES ('TMP', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (uid[email], dir_id[email] if ped["entrega"] == "domicilio" else None, ped["entrega"], estado_final,
             subtotal, desc_kit, desc_cupon, cupon["id"] if cupon else None, iva, envio, total,
             ped.get("guia") if "Enviado" in ped["estados"] else None, creado,
             mas(creado, 20 * (len(ped["estados"]) - 1)))).lastrowid
        folio = "AP-{}-{:05d}".format(creado[:4], pid)
        cur.execute("UPDATE pedidos SET folio = ? WHERE id = ?", (folio, pid))
        for sku, cant, kit, sub, desc in lineas:
            cur.execute("""INSERT INTO detalle_pedido (pedido_id, producto_id, cantidad, precio_unitario, subtotal,
                               kit_pez_id, descuento) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (pid, prod[sku]["id"], cant, prod[sku]["precio"], sub, kit_id.get(kit), desc))
            stock[sku] -= cant
            cur.execute("""INSERT INTO movimientos_inventario (producto_id, tipo, cantidad, existencia_resultante,
                               motivo, usuario_id, pedido_id, creado_en) VALUES (?, 'venta', ?, ?, ?, ?, ?, ?)""",
                        (prod[sku]["id"], -cant, stock[sku], "Venta " + folio, uid[email], pid, creado))
        # pago
        metodo = ped["metodo"]
        pagado = any(e in ped["estados"] for e in ("Pagado",))
        estado_pago = "cancelado" if estado_final == "Cancelado" else ("aprobado" if pagado else "pendiente")
        referencia = vence = marca = ult = token = None
        if metodo == "tarjeta":
            marca, ult, token = "Visa", "4242", "tok_" + os.urandom(12).hex()
        elif metodo == "oxxo":
            referencia = "".join(str(b % 10) for b in os.urandom(14))
            vence = mas(creado, 48)
        elif metodo == "spei":
            referencia = folio.replace("-", "")
        cur.execute("""INSERT INTO pagos (pedido_id, metodo, estado, referencia, marca_tarjeta, ultimos4, token,
                           monto, vence_en, creado_en) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (pid, metodo, estado_pago, referencia, marca, ult, token, total, vence, creado))
        # historial
        anterior, t = None, creado
        for i, est in enumerate(ped["estados"]):
            if i:
                t = mas(creado, 20 * i)
            nota = None
            if i == 0 and metodo == "tarjeta":
                nota = "Pago con Visa terminación 4242 aprobado (simulado)."
            elif i == 0 and metodo == "oxxo":
                nota = "Referencia OXXO generada; vence en 48 h."
            elif i == 0 and metodo == "spei":
                nota = "Esperando transferencia SPEI."
            elif est == "Pagado":
                nota = "Pago confirmado."
            elif est == "Enviado":
                nota = "Guía " + ped.get("guia", "")
            elif est == "Cancelado":
                nota = "El cliente no realizó la transferencia."
            cur.execute("""INSERT INTO historial_pedido (pedido_id, estado_anterior, estado_nuevo, usuario_id, nota,
                               creado_en) VALUES (?, ?, ?, ?, ?, ?)""",
                        (pid, anterior, est, uid[email] if i == 0 else admin, nota, t))
            if est == "Cancelado":
                for sku, cant, _k, _s, _d in lineas:
                    stock[sku] += cant
                    cur.execute("""INSERT INTO movimientos_inventario (producto_id, tipo, cantidad,
                                       existencia_resultante, motivo, usuario_id, pedido_id, creado_en)
                                   VALUES (?, 'devolucion', ?, ?, ?, ?, ?, ?)""",
                                (prod[sku]["id"], cant, stock[sku], "Cancelación del pedido " + folio, admin, pid, t))
            anterior = est
        if cupon and estado_final != "Cancelado":
            cur.execute("INSERT INTO cupon_uso (cupon_id, usuario_id, pedido_id, descuento, creado_en) VALUES (?, ?, ?, ?, ?)",
                        (cupon["id"], uid[email], pid, desc_cupon, creado))
        if ped["email"] == "cliente@anzuelopacifico.test" and estado_final == "Entregado":
            pedido_entregado = (folio, t)

    for sku, n in stock.items():
        esperado = next(p["final"] for p in PRODUCTOS if p["sku"] == sku)
        assert n == esperado, (sku, n, esperado)

    # avisos de reabasto pendientes (productos agotados)
    for i, (email, sku) in enumerate(AVISOS_PENDIENTES):
        cur.execute("INSERT INTO avisos_reabasto (producto_id, usuario_id, creado_en) VALUES (?, ?, ?)",
                    (prod[sku]["id"], uid[email], momento(6 - i, 10)))
    # un aviso ya notificado (la hielera llegó hace unos días)
    cur.execute("""INSERT INTO avisos_reabasto (producto_id, usuario_id, creado_en, notificado_en)
                   VALUES (?, ?, ?, ?)""",
                (prod["ACC-HIE-25"]["id"], uid["cliente@anzuelopacifico.test"], momento(15, 12), momento(8, 9)))

    # 2 notificaciones para el cliente de prueba
    cli = uid["cliente@anzuelopacifico.test"]
    cur.execute("INSERT INTO notificaciones (usuario_id, mensaje, enlace, leida, creado_en) VALUES (?, ?, ?, 0, ?)",
                (cli, "¡Ya llegó {}!".format(prod["ACC-HIE-25"]["nombre"]),
                 "/producto/" + prod["ACC-HIE-25"]["slug"], momento(8, 9)))
    cur.execute("INSERT INTO notificaciones (usuario_id, mensaje, enlace, leida, creado_en) VALUES (?, ?, ?, 0, ?)",
                (cli, "Tu pedido {} ahora está: Entregado.".format(pedido_entregado[0]),
                 "/cuenta/pedidos/" + pedido_entregado[0], pedido_entregado[1]))
    con.execute("COMMIT")


def main(argv):
    ruta = Config.DATABASE
    if os.path.exists(ruta):
        if "--reset" not in argv:
            print("La base {} ya existe. Usa  python3 seed.py --reset  para reiniciar los datos.".format(ruta))
            return 1
        os.remove(ruta)
        for extra in ("-wal", "-shm", "-journal"):
            if os.path.exists(ruta + extra):
                os.remove(ruta + extra)
    con = conectar(ruta)
    try:
        init_db(con)
        sembrar(con)
    except Exception:
        con.close()
        os.remove(ruta)
        raise
    resumen = {t: con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]
               for t in ("productos", "peces", "anzuelo_pez", "kits_pez", "kit_componentes", "temporadas",
                         "cupones", "pedidos", "avisos_reabasto", "notificaciones")}
    con.close()
    print("Base de datos lista en {}".format(ruta))
    print("  " + ", ".join("{} {}".format(v, k) for k, v in resumen.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
