from otree.api import Bot, Submission, expect
from . import *

class PlayerBot(Bot):
    def play_round(self):
        acepta = self.player.id_in_group % 7 != 0
        yield Consentimiento, dict(consentimiento=acepta)
        if not acepta:
            yield Submission(NoAcepta, check_html=False)
