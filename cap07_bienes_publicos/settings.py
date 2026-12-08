from os import environ

SESSION_CONFIGS = [
    dict(
        name='bienes_publicos',
        display_name='Bienes públicos',
        app_sequence=['intro', 'bienes_publicos'],
        num_demo_participants=4,
        tamano_grupo=4,
        dotacion=20,
        mpcr=0.5,
        num_rondas=10,
        limite_tiempo=True,
        tiempo_decision=60,
        segundos_alerta=30,
    ),
]

# if you set a property in SESSION_CONFIG_DEFAULTS, it will be inherited by all configs
# in SESSION_CONFIGS, except those that explicitly override it.
# the session config can be accessed from methods in your apps as self.session.config,
# e.g. self.session.config['participation_fee']

SESSION_CONFIG_DEFAULTS = dict(
    real_world_currency_per_point=1.00, participation_fee=0.00, doc=""
)

ROOMS = [
    dict(name='aula', display_name='Aula de clase'),
]

PARTICIPANT_FIELDS = ['consentimiento', 'en_juego']
SESSION_FIELDS = []

# ISO-639 code
# for example: de, fr, ja, ko, zh-hans
LANGUAGE_CODE = 'es'

# e.g. EUR, GBP, CNY, JPY
REAL_WORLD_CURRENCY_CODE = 'USD'
USE_POINTS = True

ADMIN_USERNAME = 'admin'
# for security, best to set admin password in an environment variable
ADMIN_PASSWORD = environ.get('OTREE_ADMIN_PASSWORD')

DEMO_PAGE_INTRO_HTML = """ """

SECRET_KEY = '8669523826456'
