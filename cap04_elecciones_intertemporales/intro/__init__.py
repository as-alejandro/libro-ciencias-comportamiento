from otree.api import *
from datetime import datetime
import random
from utilidades import comprobar_parametros, ahora_local, ORDENES_A, ORDENES_B


doc = """
Capítulo 4. Elecciones intertemporales. App 1: consentimiento y asignación.
Las condiciones (orden de las hojas, grupo en el diseño B y tasa visible) se asignan al
aceptar el consentimiento, en bloques equilibrados según el orden de llegada.
"""


class C(BaseConstants):
    NAME_IN_URL = 'intro'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 1


class Subsession(BaseSubsession):
    pass


def creating_session(subsession: Subsession):
    """Comprueba los parámetros, fija la fecha de la sesión y la semilla del sorteo."""
    session = subsession.session
    comprobar_parametros(session.config)
    session.vars['fecha_sesion'] = ahora_local().date().isoformat()
    semilla = session.config['semilla'] or random.SystemRandom().randrange(1, 10**9)
    session.vars['semilla'] = semilla


class Group(BaseGroup):
    pass


class Player(BasePlayer):
    consentimiento = models.BooleanField(
        label='',
        choices=[
            [True, 'Acepto participar'],
            [False, 'No acepto participar'],
        ],
        widget=widgets.RadioSelect,
    )
    hora_inicio = models.StringField(blank=True)
    # Condiciones asignadas (vacías para quien no acepta)
    grupo = models.StringField(blank=True)
    orden = models.StringField(blank=True)
    tasa_visible = models.BooleanField(blank=True)
    semilla = models.IntegerField(blank=True)


# FUNCIONES

def combinaciones(config):
    """Una combinación de cada tipo: (grupo, orden de las hojas, tasa visible)."""
    if config['diseno'] == 'A':
        base = [('todas', orden) for orden in ORDENES_A]
    else:
        base = [(grupo, orden) for grupo, ordenes in ORDENES_B.items() for orden in ordenes]
    if config['mostrar_tasa'] == 'mitad':
        visibles = [True, False]
    else:
        visibles = [config['mostrar_tasa'] == 'si']
    return [[grupo, orden, visible] for grupo, orden in base for visible in visibles]


def asignar_condiciones(player: Player):
    """
    Saca la siguiente combinación de un mazo barajado con una de cada tipo (bloques de 4,
    u 8 si la tasa se muestra a la mitad). Como solo se reparte a quien acepta, el
    equilibrio se mantiene entre quienes participan.
    """
    session = player.session
    mazo = session.vars.get('mazo', [])
    if not mazo:
        barajados = session.vars.get('mazos_barajados', 0)
        azar = random.Random(session.vars['semilla'] * 1000 + barajados)
        mazo = combinaciones(session.config)
        azar.shuffle(mazo)
        session.vars['mazos_barajados'] = barajados + 1
    grupo, orden, visible = mazo.pop(0)
    session.vars['mazo'] = mazo

    participante = player.participant
    participante.grupo = player.grupo = grupo
    participante.hojas = orden
    participante.orden = player.orden = '-'.join(orden)
    participante.tasa_visible = player.tasa_visible = visible
    player.semilla = session.vars['semilla']


# PÁGINAS

class Consentimiento(Page):
    form_model = 'player'
    form_fields = ['consentimiento']

    @staticmethod
    def before_next_page(player: Player, timeout_happened):
        player.participant.consentimiento = player.consentimiento
        # Quien recarga conserva su asignación: solo se asigna una vez
        if player.consentimiento and not player.field_maybe_none('orden'):
            player.hora_inicio = datetime.now().isoformat(timespec='seconds')
            asignar_condiciones(player)


class NoAcepta(Page):
    @staticmethod
    def is_displayed(player: Player):
        return not player.consentimiento


page_sequence = [Consentimiento, NoAcepta]
