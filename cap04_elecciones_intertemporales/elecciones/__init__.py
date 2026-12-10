from otree.api import *
import math
import random
from datetime import datetime, timedelta
from utilidades import (
    HOJAS, MAX_FILAS, tasas, monto_B, montos_hoja, dinero, hoy, fecha_texto, fechas_hoja,
    monto_hoja, lista_numeros, iniciar_cronometro, segundos_transcurridos,
)


doc = """
Capítulo 4. Elecciones intertemporales. App 2: instrucciones, práctica, control, hojas de
decisión, cuestionario, sorteo y resultado.
Cada hoja (H1 a H4) tiene una fila por tasa de tasas_anuales. En cada fila se elige entre
A (monto X en una fecha) y B (monto mayor, después de la espera).
Los datos por decisión (una fila por decisión) se descargan con la exportación personalizada.
"""


class C(BaseConstants):
    NAME_IN_URL = 'elecciones'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 1
    POSICIONES = [1, 2, 3, 4]


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


def eleccion():
    return models.StringField(choices=['A', 'B'], blank=True)


class Player(BasePlayer):
    segundos_instrucciones = models.IntegerField(blank=True)

    # Práctica (3 filas, no se paga)
    practica_f1 = eleccion()
    practica_f2 = eleccion()
    practica_f3 = eleccion()

    # Pregunta de control
    control_monto = models.IntegerField(label='¿Cuánto recibes?', widget=widgets.RadioSelect, blank=True)
    control_fecha = models.IntegerField(label='¿Cuándo?', widget=widgets.RadioSelect, blank=True)
    control_intentos = models.IntegerField(initial=0)
    control_fallido = models.BooleanField(initial=False)

    # Hojas de decisión: para cada hoja (h1 a h4) y fila (f1 a f15), la elección y el
    # tiempo en milisegundos desde que se cargó la hoja hasta el último clic en esa fila.
    for _h in range(1, 5):
        for _f in range(1, MAX_FILAS + 1):
            locals()[f'h{_h}_f{_f}'] = eleccion()
            locals()[f'h{_h}_f{_f}_ms'] = models.IntegerField(blank=True)
        locals()[f'h{_h}_posicion'] = models.IntegerField(blank=True)
        locals()[f'h{_h}_segundos'] = models.IntegerField(blank=True)
        # Variables calculadas de la hoja
        locals()[f'h{_h}_fila_cambio'] = models.IntegerField(blank=True)
        locals()[f'h{_h}_n_elecciones_A'] = models.IntegerField(blank=True)
        locals()[f'h{_h}_n_cambios'] = models.IntegerField(blank=True)
        locals()[f'h{_h}_multiple_cambio'] = models.BooleanField(blank=True)
        locals()[f'h{_h}_siempre_A'] = models.BooleanField(blank=True)
        locals()[f'h{_h}_siempre_B'] = models.BooleanField(blank=True)
        locals()[f'h{_h}_B_en_tasa_cero'] = models.BooleanField(blank=True)
        locals()[f'h{_h}_R_inferior'] = models.FloatField(blank=True)
        locals()[f'h{_h}_R_superior'] = models.FloatField(blank=True)
    del _h, _f

    # Cuestionario (blank=True para mostrar nuestros propios mensajes)
    edad = models.IntegerField(label='Edad', min=None, blank=True)
    genero = models.StringField(
        label='Género', choices=['Mujer', 'Hombre', 'Otro', 'Prefiero no decirlo'],
        widget=widgets.RadioSelectHorizontal, blank=True)
    ingresos = models.StringField(label='Ingresos mensuales', widget=widgets.RadioSelect, blank=True)
    confianza_pago = models.IntegerField(choices=list(range(0, 11)), widget=widgets.RadioSelectHorizontal,
                                         label='', blank=True)
    gasto_imprevisto = models.StringField(choices=['Sí', 'No', 'No lo sé'],
                                          widget=widgets.RadioSelectHorizontal, label='', blank=True)
    comprension = models.IntegerField(choices=list(range(1, 8)), widget=widgets.RadioSelectHorizontal,
                                      label='', blank=True)
    termino = models.BooleanField(initial=False)
    duracion_total_segundos = models.IntegerField(blank=True)

    # Sorteo y pago
    ganador = models.BooleanField(blank=True)
    pago_hoja = models.StringField(blank=True)
    pago_fila = models.IntegerField(blank=True)
    pago_opcion = models.StringField(blank=True)
    pago_monto = models.FloatField(blank=True)
    pago_fecha = models.StringField(blank=True)

    # Datos de pago: se escriben en un formulario, pero se guardan fuera de las respuestas
    # (en participant.vars) y estos campos se vacían, así no salen en la exportación.
    pago_nombre = models.StringField(label='Nombre completo', blank=True)
    pago_contacto = models.StringField(label='Número de celular o de cuenta para el pago', blank=True)


# ---------- FUNCIONES ----------

def participa(player):
    return bool(player.participant.vars.get('consentimiento'))


def hoja_en(player, posicion):
    """Hoja (por ejemplo 'H3') que el participante ve en la posición 1 a 4; None si no hay."""
    hojas = player.participant.hojas
    return hojas[posicion - 1] if posicion <= len(hojas) else None


def num(hoja):
    """'H3' -> 3."""
    return int(hoja[1])


def filas_hoja(player, hoja):
    """Filas de una hoja, con todos sus datos para la pantalla y la exportación."""
    config = player.session.config
    x = monto_hoja(config, hoja)
    fechas = fechas_hoja(player.session, hoja)
    filas = []
    for i, (r, b) in enumerate(zip(tasas(config), montos_hoja(config, x)), start=1):
        filas.append(dict(
            fila=i, tasa=r, tasa_texto=f'{r:g}', monto_a=x, monto_b=b,
            texto_a=dinero(config, x), texto_b=dinero(config, b),
            campo=f'h{num(hoja)}_f{i}', campo_ms=f'h{num(hoja)}_f{i}_ms',
            dias_a=fechas['dias_a'], dias_b=fechas['dias_b'],
            fecha_a=fechas['fecha_a'], fecha_b=fechas['fecha_b'],
        ))
    return filas


def calcular_variables_hoja(player, hoja):
    """Variables por hoja: fila de cambio, número de A, cambios, censura y tasas límite."""
    n = num(hoja)
    filas = filas_hoja(player, hoja)
    elecciones = [player.field_maybe_none(f['campo']) for f in filas]
    primera_b = next((f['fila'] for f, e in zip(filas, elecciones) if e == 'B'), None)
    cambios = sum(1 for a, b in zip(elecciones, elecciones[1:]) if a != b)
    siempre_a = all(e == 'A' for e in elecciones)
    siempre_b = all(e == 'B' for e in elecciones)
    setattr(player, f'h{n}_fila_cambio', primera_b)
    setattr(player, f'h{n}_n_elecciones_A', elecciones.count('A'))
    setattr(player, f'h{n}_n_cambios', cambios)
    setattr(player, f'h{n}_multiple_cambio', cambios > 1)
    setattr(player, f'h{n}_siempre_A', siempre_a)
    setattr(player, f'h{n}_siempre_B', siempre_b)
    setattr(player, f'h{n}_B_en_tasa_cero', any(e == 'B' and f['tasa'] == 0 for f, e in zip(filas, elecciones)))
    # Tasas límite: solo con un único cambio de A a B y sin censura
    if cambios == 1 and elecciones[0] == 'A':
        setattr(player, f'h{n}_R_inferior', filas[primera_b - 2]['tasa'])
        setattr(player, f'h{n}_R_superior', filas[primera_b - 1]['tasa'])


def opciones_control(player):
    """Datos de la pregunta de control: montos y fechas posibles, y cuál es el correcto."""
    session = player.session
    config = session.config
    r = tasas(config)
    tasa = r[5] if len(r) >= 6 else r[-1]
    practica = config['monto_practica']
    b_control = monto_B(practica, tasa, config['espera_dias'], config['decimales'])
    otro = monto_B(practica, r[-1], config['espera_dias'], config['decimales'])
    if otro == b_control:
        otro = b_control + (b_control - practica)
    fecha_b = hoy(session) + timedelta(days=config['espera_dias'])
    fecha_otra = fecha_b + timedelta(days=config['retraso_inicial_dias'])
    dias_otra = config['espera_dias'] + config['retraso_inicial_dias']
    return dict(
        b_control=b_control,
        texto_b=dinero(config, b_control),
        texto_practica=dinero(config, practica),
        texto_fecha_b=fecha_texto(config, fecha_b, config['espera_dias']),
        montos=[[1, dinero(config, b_control)], [2, dinero(config, practica)], [3, dinero(config, otro)]],
        fechas=[[1, fecha_texto(config, fecha_b, config['espera_dias'])], [2, 'hoy'],
                [3, fecha_texto(config, fecha_otra, dias_otra)]],
    )


def en_orden_aleatorio(player, pregunta, opciones):
    azar = random.Random(f'{player.participant.code}-{pregunta}')
    opciones = list(opciones)
    azar.shuffle(opciones)
    return opciones


def control_monto_choices(player):
    return en_orden_aleatorio(player, 'control_monto', opciones_control(player)['montos'])


def control_fecha_choices(player):
    return en_orden_aleatorio(player, 'control_fecha', opciones_control(player)['fechas'])


def ingresos_choices(player):
    rangos = [r.strip() for r in player.session.config['rangos_ingresos'].split('|')]
    return rangos + ['Prefiero no decirlo']


def sortear_fila(player, azar):
    """Elige al azar, con igual probabilidad, una fila de todas las hojas y anota el pago."""
    config = player.session.config
    candidatas = [(hoja, f) for hoja in player.participant.hojas for f in filas_hoja(player, hoja)]
    hoja, f = azar.choice(candidatas)
    opcion = player.field_maybe_none(f['campo'])
    player.ganador = True
    player.pago_hoja = hoja
    player.pago_fila = f['fila']
    player.pago_opcion = opcion
    if opcion == 'A':
        player.pago_monto, player.pago_fecha = f['monto_a'], f['fecha_a']
    else:
        player.pago_monto, player.pago_fecha = f['monto_b'], f['fecha_b']


def sorteo_exacto(subsession: Subsession):
    """Modo exacto: ganan (participantes que terminaron ÷ prob_pago, hacia arriba) personas."""
    session = subsession.session
    config = session.config
    if config['tipo_incentivo'] == 'hipotetico' or config['modo_sorteo'] != 'exacto':
        return
    terminaron = [p for p in subsession.get_players() if participa(p) and p.termino]
    if not terminaron:
        return
    azar = random.Random(session.vars['semilla'])
    n_ganadores = math.ceil(len(terminaron) / config['prob_pago'])
    ganadores = azar.sample(terminaron, n_ganadores)
    for p in terminaron:
        p.ganador = False
    for p in ganadores:
        sortear_fila(p, azar)


# ---------- PÁGINAS ----------

class Instrucciones(Page):
    @staticmethod
    def is_displayed(player: Player):
        return participa(player)

    @staticmethod
    def vars_for_template(player: Player):
        iniciar_cronometro(player, 'instrucciones')
        iniciar_cronometro(player, 'total')
        return dict(n_hojas=len(player.participant.hojas))

    @staticmethod
    def before_next_page(player: Player, timeout_happened):
        player.segundos_instrucciones = segundos_transcurridos(player, 'instrucciones')


class Practica(Page):
    form_model = 'player'
    form_fields = ['practica_f1', 'practica_f2', 'practica_f3']
    template_name = 'elecciones/Hoja.html'

    @staticmethod
    def is_displayed(player: Player):
        return participa(player)

    @staticmethod
    def vars_for_template(player: Player):
        config = player.session.config
        fecha_b = hoy(player.session) + timedelta(days=config['espera_dias'])
        texto_b = fecha_texto(config, fecha_b, config['espera_dias'])
        montos = lista_numeros(config['montos_B_practica'], 'montos_B_practica')
        filas = [dict(fila=i, campo=f'practica_f{i}', campo_ms='', tasa_texto='',
                      texto_a=dinero(config, config['monto_practica']), texto_b=dinero(config, b))
                 for i, b in enumerate(montos, start=1)]
        return dict(practica=True, filas=filas, fecha_a='hoy', fecha_b=texto_b, mostrar_tasa=False,
                    titulo='Práctica, no se paga')

    @staticmethod
    def error_message(player: Player, values):
        if any(values[c] is None for c in values):
            return 'Elige una opción en todas las filas.'


class Control(Page):
    form_model = 'player'
    form_fields = ['control_monto', 'control_fecha']

    @staticmethod
    def is_displayed(player: Player):
        return participa(player)

    @staticmethod
    def vars_for_template(player: Player):
        return opciones_control(player)

    @staticmethod
    def error_message(player: Player, values):
        player.control_intentos += 1
        errores = {}
        if values['control_monto'] is None:
            errores['control_monto'] = 'Elige una de las opciones.'
        if values['control_fecha'] is None:
            errores['control_fecha'] = 'Elige una de las opciones.'
        if errores:
            player.control_intentos -= 1  # no cuenta como intento si dejó algo sin responder
            return errores
        correcto = values['control_monto'] == 1 and values['control_fecha'] == 1
        if correcto:
            return None
        if player.control_intentos < 2:
            return 'La respuesta no es correcta. Vuelve a intentarlo.'
        player.control_fallido = True  # segundo intento fallido: se muestra la respuesta y se sigue


class ControlRespuesta(Page):
    @staticmethod
    def is_displayed(player: Player):
        return participa(player) and player.control_fallido

    @staticmethod
    def vars_for_template(player: Player):
        return opciones_control(player)


class Hoja(Page):
    """Base de las cuatro pantallas de hoja. Cada una solo cambia su posición."""
    form_model = 'player'
    template_name = 'elecciones/Hoja.html'
    posicion = None


def hoja_aqui(player, posicion):
    return participa(player) and hoja_en(player, posicion) is not None


def campos_hoja(player, posicion):
    hoja = hoja_en(player, posicion)
    filas = filas_hoja(player, hoja)
    return [f['campo'] for f in filas] + [f['campo_ms'] for f in filas]


def datos_hoja(player, posicion):
    config = player.session.config
    hoja = hoja_en(player, posicion)
    iniciar_cronometro(player, f'hoja_{hoja}')
    filas = filas_hoja(player, hoja)
    fechas = fechas_hoja(player.session, hoja)
    return dict(
        practica=False, filas=filas, fecha_a=fechas['texto_a'], fecha_b=fechas['texto_b'],
        mostrar_tasa=player.participant.tasa_visible,
        titulo=f'Tabla {posicion} de {len(player.participant.hojas)}',
    )


def errores_hoja(player, posicion, values):
    hoja = hoja_en(player, posicion)
    if any(values[f['campo']] is None for f in filas_hoja(player, hoja)):
        return 'Elige una opción en todas las filas antes de continuar.'


def al_salir_de_hoja(player, posicion):
    hoja = hoja_en(player, posicion)
    setattr(player, f'h{num(hoja)}_posicion', posicion)
    setattr(player, f'h{num(hoja)}_segundos', segundos_transcurridos(player, f'hoja_{hoja}'))
    calcular_variables_hoja(player, hoja)


class Hoja1(Hoja):
    @staticmethod
    def is_displayed(player): return hoja_aqui(player, 1)
    @staticmethod
    def get_form_fields(player): return campos_hoja(player, 1)
    @staticmethod
    def vars_for_template(player): return datos_hoja(player, 1)
    @staticmethod
    def error_message(player, values): return errores_hoja(player, 1, values)
    @staticmethod
    def before_next_page(player, timeout_happened): al_salir_de_hoja(player, 1)


class Hoja2(Hoja):
    @staticmethod
    def is_displayed(player): return hoja_aqui(player, 2)
    @staticmethod
    def get_form_fields(player): return campos_hoja(player, 2)
    @staticmethod
    def vars_for_template(player): return datos_hoja(player, 2)
    @staticmethod
    def error_message(player, values): return errores_hoja(player, 2, values)
    @staticmethod
    def before_next_page(player, timeout_happened): al_salir_de_hoja(player, 2)


class Hoja3(Hoja):
    @staticmethod
    def is_displayed(player): return hoja_aqui(player, 3)
    @staticmethod
    def get_form_fields(player): return campos_hoja(player, 3)
    @staticmethod
    def vars_for_template(player): return datos_hoja(player, 3)
    @staticmethod
    def error_message(player, values): return errores_hoja(player, 3, values)
    @staticmethod
    def before_next_page(player, timeout_happened): al_salir_de_hoja(player, 3)


class Hoja4(Hoja):
    @staticmethod
    def is_displayed(player): return hoja_aqui(player, 4)
    @staticmethod
    def get_form_fields(player): return campos_hoja(player, 4)
    @staticmethod
    def vars_for_template(player): return datos_hoja(player, 4)
    @staticmethod
    def error_message(player, values): return errores_hoja(player, 4, values)
    @staticmethod
    def before_next_page(player, timeout_happened): al_salir_de_hoja(player, 4)


OBLIGATORIAS = dict(
    edad='Ingresa tu edad como un número entero.', genero='Elige una de las opciones.',
    ingresos='Elige una de las opciones.', confianza_pago='Elige una de las opciones.',
    gasto_imprevisto='Elige una de las opciones.', comprension='Elige una de las opciones.',
)


class Cuestionario(Page):
    form_model = 'player'
    form_fields = ['edad', 'genero', 'ingresos', 'confianza_pago', 'gasto_imprevisto', 'comprension']

    @staticmethod
    def is_displayed(player: Player):
        return participa(player)

    @staticmethod
    def vars_for_template(player: Player):
        config = player.session.config
        mensaje = OBLIGATORIAS['edad']
        return dict(monto_grande=dinero(config, config['monto_grande']),
                    rangos=dict(edad=dict(min=15, max=99, vacio=mensaje, unico=mensaje)))

    @staticmethod
    def error_message(player: Player, values):
        errores = {campo: mensaje for campo, mensaje in OBLIGATORIAS.items() if values[campo] is None}
        if values['edad'] is not None and not 15 <= values['edad'] <= 99:
            errores['edad'] = OBLIGATORIAS['edad']
        return errores

    @staticmethod
    def before_next_page(player: Player, timeout_happened):
        player.termino = True
        player.duracion_total_segundos = segundos_transcurridos(player, 'total')
        config = player.session.config
        # Modo independiente: cada persona se sortea ahora, sin esperar a nadie
        if config['tipo_incentivo'] != 'hipotetico' and config['modo_sorteo'] == 'independiente':
            azar = random.Random(f"{player.session.vars['semilla']}-{player.participant.code}")
            if azar.random() < 1 / config['prob_pago']:
                sortear_fila(player, azar)
            else:
                player.ganador = False


class EsperaSorteo(WaitPage):
    wait_for_all_groups = True
    after_all_players_arrive = sorteo_exacto
    title_text = 'Espera un momento'
    body_text = 'Estamos esperando a que todos terminen para hacer el sorteo.'

    @staticmethod
    def is_displayed(player: Player):
        config = player.session.config
        return (participa(player) and config['tipo_incentivo'] != 'hipotetico'
                and config['modo_sorteo'] == 'exacto')


class Resultado(Page):
    @staticmethod
    def is_displayed(player: Player):
        return participa(player)

    @staticmethod
    def vars_for_template(player: Player):
        config = player.session.config
        resumen = []
        for posicion, hoja in enumerate(player.participant.hojas, start=1):
            n = num(hoja)
            fila = player.field_maybe_none(f'h{n}_fila_cambio')
            if fila is None:
                texto = 'elegiste A en todas las filas'
            elif player.field_maybe_none(f'h{n}_siempre_B'):
                texto = 'elegiste B en todas las filas'
            else:
                texto = f'empezaste a elegir B en la fila {fila}'
            resumen.append(dict(posicion=posicion, texto=texto))
        datos = dict(resumen=resumen, incentivo=config['tipo_incentivo'],
                     ganador=player.field_maybe_none('ganador'))
        if player.field_maybe_none('ganador'):
            fechas = fechas_hoja(player.session, player.pago_hoja)
            dias = fechas['dias_a'] if player.pago_opcion == 'A' else fechas['dias_b']
            fecha = datetime.fromisoformat(player.pago_fecha).date()
            datos.update(
                pago_tabla=player.participant.hojas.index(player.pago_hoja) + 1,
                pago_monto=dinero(config, player.pago_monto),
                pago_fecha=fecha_texto(config, fecha, dias),
            )
        return datos


class DatosPago(Page):
    form_model = 'player'
    form_fields = ['pago_nombre', 'pago_contacto']

    @staticmethod
    def is_displayed(player: Player):
        return (participa(player) and player.field_maybe_none('ganador')
                and player.session.config['tipo_incentivo'] == 'real')

    @staticmethod
    def error_message(player: Player, values):
        errores = {}
        for campo in ['pago_nombre', 'pago_contacto']:
            if not (values[campo] or '').strip():
                errores[campo] = 'Completa este campo.'
        return errores

    @staticmethod
    def before_next_page(player: Player, timeout_happened):
        # Los datos de pago se guardan aparte y se borran de los campos de respuesta
        player.participant.vars['datos_pago'] = dict(nombre=player.pago_nombre,
                                                    contacto=player.pago_contacto)
        player.pago_nombre = ''
        player.pago_contacto = ''


class Fin(Page):
    @staticmethod
    def is_displayed(player: Player):
        return participa(player)


page_sequence = [Instrucciones, Practica, Control, ControlRespuesta,
                 Hoja1, Hoja2, Hoja3, Hoja4,
                 Cuestionario, EsperaSorteo, Resultado, DatosPago, Fin]


# ---------- EXPORTACIÓN (una fila por decisión) ----------

def custom_export(players):
    yield ['sesion', 'participante', 'diseno', 'grupo', 'orden', 'tasa_visible', 'hoja', 'posicion_hoja',
           'fila', 'tasa_anual', 'monto_A', 'fecha_A', 'dias_A', 'monto_B', 'fecha_B', 'dias_B',
           'eleccion', 'eligio_B', 'ms_desde_inicio_hoja', 'fila_cambio_hoja', 'multiple_cambio_hoja',
           'ganador', 'fila_pagada']
    for p in players:
        if not participa(p) or not p.participant.vars.get('hojas'):
            continue
        config = p.session.config
        for hoja in p.participant.hojas:
            n = num(hoja)
            for f in filas_hoja(p, hoja):
                e = p.field_maybe_none(f['campo'])
                if e is None:
                    continue
                pagada = (p.field_maybe_none('pago_hoja') == hoja and p.field_maybe_none('pago_fila') == f['fila'])
                yield [p.session.code, p.participant.code, config['diseno'], p.participant.grupo,
                       '-'.join(p.participant.hojas), p.participant.tasa_visible, hoja,
                       p.field_maybe_none(f'h{n}_posicion'), f['fila'], f['tasa'],
                       f['monto_a'], f['fecha_a'], f['dias_a'], f['monto_b'], f['fecha_b'], f['dias_b'],
                       e, int(e == 'B'), p.field_maybe_none(f['campo_ms']),
                       p.field_maybe_none(f'h{n}_fila_cambio'), p.field_maybe_none(f'h{n}_multiple_cambio'),
                       p.field_maybe_none('ganador'), int(pagada)]


# ---------- INFORME PARA EL DOCENTE (pestaña Report) ----------

NOMBRES_HOJA = {
    'H1': 'Monto pequeño, A hoy',
    'H2': 'Monto pequeño, A con retraso',
    'H3': 'Monto grande, A hoy',
    'H4': 'Monto grande, A con retraso',
}


def vars_for_admin_report(subsession: Subsession):
    session = subsession.session
    config = session.config
    jugadores = [p for p in subsession.get_players() if participa(p)]
    terminaron = [p for p in jugadores if p.termino]

    # % que elige B en cada fila, por hoja (solo quienes respondieron esa hoja)
    lista_tasas = tasas(config)
    curvas = []
    for hoja in ['H1', 'H2', 'H3', 'H4']:
        n = num(hoja)
        con_hoja = [p for p in jugadores if p.field_maybe_none(f'h{n}_n_cambios') is not None]
        if not con_hoja:
            continue
        porcentajes = []
        for i in range(1, len(lista_tasas) + 1):
            elecciones = [p.field_maybe_none(f'h{n}_f{i}') for p in con_hoja]
            porcentajes.append(round(100 * elecciones.count('B') / len(elecciones), 1))
        curvas.append(dict(hoja=hoja, nombre=f'{hoja}: {NOMBRES_HOJA[hoja]}', n=len(con_hoja),
                           porcentajes=porcentajes,
                           multiples=sum(1 for p in con_hoja if p.field_maybe_none(f'h{n}_multiple_cambio'))))

    # Ganadores y datos de pago (solo aquí, no salen en la exportación de datos)
    ganadores = []
    for p in jugadores:
        if p.field_maybe_none('ganador'):
            datos = p.participant.vars.get('datos_pago', {})
            fecha = datetime.fromisoformat(p.pago_fecha).date()
            ganadores.append(dict(
                nombre=datos.get('nombre') or '(aún no llena sus datos)', 
                contacto=datos.get('contacto', ''),
                hoja=p.pago_hoja, fila=p.pago_fila, opcion=p.pago_opcion,
                monto=dinero(config, p.pago_monto), monto_numero=p.pago_monto,
                fecha=fecha.strftime('%d/%m/%Y'),
            ))
    ganadores.sort(key=lambda g: g['fecha'])

    return dict(
        n_participantes=len(jugadores), n_terminaron=len(terminaron),
        n_ganadores=len(ganadores), ganadores=ganadores,
        total_pagar=dinero(config, sum(g['monto_numero'] for g in ganadores)),
        datos=dict(tasas=[f'{r:g} %' for r in lista_tasas], curvas=curvas),
        sorteo_pendiente=(config['tipo_incentivo'] != 'hipotetico' and config['modo_sorteo'] == 'exacto'
                          and len(terminaron) > 0 and not ganadores),
        hipotetico=config['tipo_incentivo'] == 'hipotetico',
    )
