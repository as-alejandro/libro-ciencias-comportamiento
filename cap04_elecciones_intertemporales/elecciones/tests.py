from otree.api import Bot, Submission, SubmissionMustFail, expect
from . import *
from otree.database import db

# Estrategias de prueba según el participante
def elecciones_para(estrategia, n_filas):
    if estrategia == 'siempre_A':
        return ['A'] * n_filas
    if estrategia == 'siempre_B':
        return ['B'] * n_filas
    if estrategia == 'un_cambio':
        return ['A'] * 4 + ['B'] * (n_filas - 4)
    return ['A', 'B', 'A', 'B'] + ['B'] * (n_filas - 4)  # varios cambios


class PlayerBot(Bot):
    def play_round(self):
        if not self.participant.vars.get('consentimiento'):
            return
        estrategia = ['siempre_A', 'siempre_B', 'un_cambio', 'varios'][self.player.id_in_group % 4]
        yield Submission(Instrucciones, check_html=False)
        yield SubmissionMustFail(Practica, dict(practica_f1='A'), check_html=False)
        yield Submission(Practica, dict(practica_f1='A', practica_f2='B', practica_f3='B'), check_html=False)
        # Control: un intento fallido y luego el correcto (o dos fallidos para algunos)
        if self.player.id_in_group % 3 == 0:
            yield SubmissionMustFail(Control, dict(control_monto=2, control_fecha=1))
            yield Control, dict(control_monto=3, control_fecha=2)
            expect(self.player.control_fallido, True)
            yield Submission(ControlRespuesta, check_html=False)
        else:
            yield SubmissionMustFail(Control, dict(control_monto=2, control_fecha=1))
            yield Control, dict(control_monto=1, control_fecha=1)
            expect(self.player.control_fallido, False)
        expect(self.player.control_intentos, 2)

        paginas = [Hoja1, Hoja2, Hoja3, Hoja4]
        for posicion, hoja in enumerate(self.participant.hojas, start=1):
            filas = filas_hoja(self.player, hoja)
            elecciones = elecciones_para(estrategia, len(filas))
            datos = {f['campo']: e for f, e in zip(filas, elecciones)}
            datos.update({f['campo_ms']: 1000 * f['fila'] for f in filas})
            incompleto = dict(datos); incompleto.pop(filas[-1]['campo'])
            yield SubmissionMustFail(paginas[posicion - 1], incompleto, check_html=False)
            yield Submission(paginas[posicion - 1], datos, check_html=False)
            n = num(hoja)
            db.expire_all()  # vuelve a leer de la base de datos lo que guardó el servidor
            p = self.player
            if estrategia == 'siempre_A':
                expect(p.field_maybe_none(f'h{n}_fila_cambio'), None)
                expect(getattr(p, f'h{n}_siempre_A'), True)
            if estrategia == 'siempre_B':
                expect(getattr(p, f'h{n}_siempre_B'), True)
                expect(getattr(p, f'h{n}_B_en_tasa_cero'), True)
                expect(p.field_maybe_none(f'h{n}_R_inferior'), None)
            if estrategia == 'un_cambio':
                expect(getattr(p, f'h{n}_fila_cambio'), 5)
                expect(getattr(p, f'h{n}_n_cambios'), 1)
                expect(getattr(p, f'h{n}_R_inferior'), filas[3]['tasa'])
                expect(getattr(p, f'h{n}_R_superior'), filas[4]['tasa'])
            if estrategia == 'varios':
                expect(getattr(p, f'h{n}_multiple_cambio'), True)
                expect(p.field_maybe_none(f'h{n}_R_inferior'), None)
            expect(getattr(p, f'h{n}_posicion'), posicion)

        yield SubmissionMustFail(Cuestionario, dict(edad=22))
        yield Cuestionario, dict(edad=22, genero='Mujer', ingresos='Prefiero no decirlo',
                                 confianza_pago=7, gasto_imprevisto='No lo sé', comprension=6)
        db.expire_all()
        p = self.player
        if p.field_maybe_none('ganador'):
            # El pago coincide con la elección registrada en esa fila
            filas = filas_hoja(p, p.pago_hoja)
            f = filas[p.pago_fila - 1]
            elegida = getattr(p, f['campo'])
            expect(p.pago_opcion, elegida)
            expect(p.pago_monto, f['monto_a'] if elegida == 'A' else f['monto_b'])
        yield Submission(Resultado, check_html=False)
        if p.field_maybe_none('ganador') and self.session.config['tipo_incentivo'] == 'real':
            yield SubmissionMustFail(DatosPago, dict(pago_nombre='Ana'))
            yield DatosPago, dict(pago_nombre='Ana Pérez', pago_contacto='3001234567')
            db.expire_all()
            p = self.player
            expect(p.pago_nombre, '')
            expect(self.participant.vars['datos_pago']['contacto'], '3001234567')
        yield Submission(Fin, check_html=False)
