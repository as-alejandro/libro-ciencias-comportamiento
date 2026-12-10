from os import environ

SESSION_CONFIGS = [
    dict(
        name='elecciones_intertemporales',
        display_name='Elecciones intertemporales',
        doc="""
        <b>Valores posibles de los parámetros</b> (escríbelos exactamente así, sin tildes):<br>
        <b>diseno:</b> A (todos responden las 4 hojas) · B (grupo pequeño: hojas 1 y 2; grupo grande: hojas 3 y 4)<br>
        <b>tasas_anuales:</b> tasas en %, de menor a mayor, separadas por |. El número de filas de cada hoja es el número de tasas (máximo 15)<br>
        <b>moneda:</b> COP · USD · EUR · MXN · ARS · CLP · PEN<br>
        <b>decimales:</b> 0 · 2<br>
        <b>formato_fecha:</b> fecha · demora · ambos<br>
        <b>tipo_incentivo:</b> real · hipotetico · puntos<br>
        <b>prob_pago:</b> se paga a 1 de cada prob_pago participantes (por ejemplo, 10)<br>
        <b>modo_sorteo:</b> exacto (número fijo de ganadores, al final) · independiente (cada persona gana con probabilidad 1/prob_pago)<br>
        <b>mostrar_tasa:</b> si · no · mitad (a la mitad de los participantes, equilibrado)<br>
        <b>montos_B_practica:</b> 3 montos separados por |<br>
        <b>rangos_ingresos:</b> opciones de ingreso mensual separadas por |<br>
        <b>semilla:</b> 0 para un sorteo distinto cada vez, u otro número para repetir el mismo sorteo<br>
        """,
        app_sequence=['intro', 'elecciones'],
        num_demo_participants=4,

        # Diseño
        diseno='A',
        monto_pequeno=40000,
        monto_grande=400000,
        tasas_anuales='0|25|50|100|150|200|300|500|800|1300',
        espera_dias=28,
        retraso_inicial_dias=28,

        # Presentación
        moneda='COP',
        decimales=0,
        formato_fecha='ambos',
        mostrar_tasa='no',
        duracion_minutos=20,

        # Pago
        tipo_incentivo='real',
        prob_pago=10,
        modo_sorteo='exacto',
        hora_pago_hoy='al terminar la sesión',
        medio_pago='Nequi, Daviplata o transferencia',

        # Práctica
        monto_practica=50000,
        montos_B_practica='50500|52000|55000',

        # Cuestionario
        rangos_ingresos='Menos de 1.000.000|De 1.000.000 a 2.000.000|De 2.000.000 a 4.000.000|Más de 4.000.000',

        semilla=0,
    ),
]

SESSION_CONFIG_DEFAULTS = dict(
    real_world_currency_per_point=1.00, participation_fee=0.00, doc=""
)

PARTICIPANT_FIELDS = [
    'consentimiento', 'grupo', 'orden', 'hojas', 'tasa_visible',
]
SESSION_FIELDS = []

LANGUAGE_CODE = 'es'
REAL_WORLD_CURRENCY_CODE = 'COP'
USE_POINTS = True

ROOMS = [
    dict(name='aula_1', display_name='Aula 1'),
    dict(name='aula_2', display_name='Aula 2'),
    dict(name='aula_3', display_name='Aula 3'),
    dict(name='aula_4', display_name='Aula 4'),
    dict(name='aula_5', display_name='Aula 5'),
]

ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = environ.get('OTREE_ADMIN_PASSWORD')

DEMO_PAGE_INTRO_HTML = """ """

SECRET_KEY = '4176203994551'

INSTALLED_APPS = ['otree']
