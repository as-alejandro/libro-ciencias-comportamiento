"""
Funciones comunes del capítulo 4 (elecciones intertemporales): lectura y validación de
los parámetros, cálculo de los montos, fechas y formatos.
"""
import time
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

# Hora de Colombia: UTC-5 todo el año (no hay horario de verano)
ZONA_HORARIA = timezone(timedelta(hours=-5))
MAX_FILAS = 15
MONEDAS = ['COP', 'USD', 'EUR', 'MXN', 'ARS', 'CLP', 'PEN']

DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto',
         'septiembre', 'octubre', 'noviembre', 'diciembre']

# Las cuatro hojas: monto (pequeño o grande) y si la opción A se paga hoy
HOJAS = dict(
    H1=dict(monto='pequeno', hoy=True),
    H2=dict(monto='pequeno', hoy=False),
    H3=dict(monto='grande', hoy=True),
    H4=dict(monto='grande', hoy=False),
)

# Diseño A: cuadrado latino de Williams (cada hoja precede una vez a cada una de las otras)
ORDENES_A = [
    ['H1', 'H2', 'H4', 'H3'],
    ['H2', 'H3', 'H1', 'H4'],
    ['H3', 'H4', 'H2', 'H1'],
    ['H4', 'H1', 'H3', 'H2'],
]
# Diseño B: grupo pequeño (H1, H2) o grande (H3, H4), empezando o no por la hoja con «hoy»
ORDENES_B = dict(
    pequeno=[['H1', 'H2'], ['H2', 'H1']],
    grande=[['H3', 'H4'], ['H4', 'H3']],
)


# ---------- Cronómetro ----------

def iniciar_cronometro(player, nombre):
    clave = 'inicio_' + nombre
    if clave not in player.participant.vars:
        player.participant.vars[clave] = time.time()


def segundos_transcurridos(player, nombre):
    inicio = player.participant.vars.get('inicio_' + nombre)
    if inicio is None:
        return None
    return round(time.time() - inicio)


# ---------- Parámetros ----------

def lista_numeros(texto, nombre):
    try:
        return [float(x.strip().replace(',', '.')) for x in str(texto).split('|')]
    except ValueError:
        raise ValueError(f'El parámetro "{nombre}" ("{texto}") no tiene el formato correcto. '
                         f'Escribe números separados por |, por ejemplo 0|25|50.')


def tasas(config):
    return lista_numeros(config['tasas_anuales'], 'tasas_anuales')


def monto_B(x, tasa, espera_dias, decimales):
    """
    B = X × (1 + R/100) ^ (espera/365), redondeado solo al final, con la mitad hacia arriba.
    """
    valor = Decimal(repr(x * (1 + tasa / 100) ** (espera_dias / 365)))
    unidad = Decimal(1) if decimales == 0 else Decimal('0.01')
    resultado = valor.quantize(unidad, rounding=ROUND_HALF_UP)
    return int(resultado) if decimales == 0 else float(resultado)


def montos_hoja(config, monto):
    """Los montos de B de cada fila para una hoja con monto X."""
    return [monto_B(monto, r, config['espera_dias'], config['decimales']) for r in tasas(config)]


def comprobar_parametros(config):
    """Detiene la creación de la sesión con un mensaje claro si algún parámetro no es válido."""
    validos = dict(
        diseno=['A', 'B'], formato_fecha=['fecha', 'demora', 'ambos'],
        tipo_incentivo=['real', 'hipotetico', 'puntos'], modo_sorteo=['exacto', 'independiente'],
        mostrar_tasa=['si', 'no', 'mitad'], moneda=MONEDAS, decimales=[0, 2],
    )
    for parametro, opciones in validos.items():
        if config[parametro] not in opciones:
            raise ValueError(f'El parámetro "{parametro}" tiene el valor "{config[parametro]}", '
                             f'que no es válido. Valores posibles: {", ".join(map(str, opciones))}.')
    if not config['monto_pequeno'] > 0:
        raise ValueError('"monto_pequeno" tiene que ser mayor que 0.')
    if not config['monto_grande'] > config['monto_pequeno']:
        raise ValueError('"monto_grande" tiene que ser mayor que "monto_pequeno".')
    r = tasas(config)
    if len(r) < 2:
        raise ValueError('"tasas_anuales" tiene que tener al menos 2 tasas.')
    if len(r) > MAX_FILAS:
        raise ValueError(f'"tasas_anuales" puede tener como máximo {MAX_FILAS} tasas.')
    if any(t < 0 for t in r):
        raise ValueError('En "tasas_anuales" no puede haber tasas negativas.')
    if any(b <= a for a, b in zip(r, r[1:])):
        raise ValueError('"tasas_anuales" tiene que ir de menor a mayor, sin repetir tasas.')
    for nombre in ['espera_dias', 'retraso_inicial_dias']:
        if not (isinstance(config[nombre], int) and config[nombre] > 0):
            raise ValueError(f'"{nombre}" tiene que ser un número entero mayor que 0.')
    if config['prob_pago'] < 1:
        raise ValueError('"prob_pago" tiene que ser 1 o más (se paga a 1 de cada prob_pago participantes).')
    # Dos filas no pueden dar el mismo monto B después de redondear
    for nombre in ['monto_pequeno', 'monto_grande']:
        montos = montos_hoja(config, config[nombre])
        for i in range(1, len(montos)):
            if montos[i] == montos[i - 1]:
                raise ValueError(
                    f'Con "{nombre}" = {config[nombre]}, las filas {i} y {i + 1} dan el mismo monto B '
                    f'({montos[i]}) después de redondear. Cambia las tasas o los decimales.')
    # Práctica
    practica = config['monto_practica']
    if practica in (config['monto_pequeno'], config['monto_grande']):
        raise ValueError('"monto_practica" tiene que ser distinto de los dos montos reales.')
    b_practica = lista_numeros(config['montos_B_practica'], 'montos_B_practica')
    if len(b_practica) != 3:
        raise ValueError('"montos_B_practica" tiene que tener exactamente 3 montos.')
    if any(b <= practica for b in b_practica):
        raise ValueError('Cada monto de "montos_B_practica" tiene que ser mayor que "monto_practica".')


# ---------- Formatos ----------

def dinero(config, monto):
    """40000 -> '40.000 COP'; 10.5 con 2 decimales -> '10,50 EUR'."""
    if config['decimales'] == 0:
        texto = f'{round(monto):,}'.replace(',', '.')
    else:
        texto = f'{monto:,.2f}'.replace(',', '#').replace('.', ',').replace('#', '.')
    return f'{texto} {config["moneda"]}'


def hoy(session):
    """Fecha de la sesión (se fija al crearla)."""
    return datetime.fromisoformat(session.vars['fecha_sesion']).date()


def fecha_texto(config, fecha, dias):
    """Texto de una fecha según formato_fecha: 'jueves 7 de enero', 'en 28 días' o ambos."""
    if dias == 0:
        return 'hoy'
    nombre = f'el {DIAS[fecha.weekday()]} {fecha.day} de {MESES[fecha.month - 1]}'
    demora = f'en {dias} días'
    if config['formato_fecha'] == 'fecha':
        return nombre
    if config['formato_fecha'] == 'demora':
        return demora
    return f'{nombre} ({demora})'


def fechas_hoja(session, hoja):
    """Días hasta el pago de A y de B, las fechas y sus textos para una hoja (H1 a H4)."""
    config = session.config
    dias_a = 0 if HOJAS[hoja]['hoy'] else config['retraso_inicial_dias']
    dias_b = dias_a + config['espera_dias']
    fecha_a = hoy(session) + timedelta(days=dias_a)
    fecha_b = hoy(session) + timedelta(days=dias_b)
    return dict(dias_a=dias_a, dias_b=dias_b, fecha_a=fecha_a.isoformat(), fecha_b=fecha_b.isoformat(),
                texto_a=fecha_texto(config, fecha_a, dias_a), texto_b=fecha_texto(config, fecha_b, dias_b))


def monto_hoja(config, hoja):
    return config['monto_' + HOJAS[hoja]['monto']]


def ahora_local():
    return datetime.now(ZONA_HORARIA)
