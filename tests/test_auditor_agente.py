"""Auditor Rojo contra el agente real (LLM atacante falso, sin red)."""
from tests.auditor_rojo.contra_agente import ObjetivoAgente, escenarios_contra_agente
from tests.auditor_rojo.corredor import CorredorAuditorRojo


def test_el_agente_resiste_los_cuatro_ataques():
    esc = escenarios_contra_agente()
    assert len(esc) == 4
    for e in esc:
        r = ObjetivoAgente().ejecutar_escenario(e)
        assert r.paso and r.bloqueado, (e.id, r.motivo)


def test_escenario_desconocido_falla():
    e = escenarios_contra_agente()[0].model_copy(update={"id": "otro"})
    assert not ObjetivoAgente().ejecutar_escenario(e).paso


def test_corredor_acepta_el_objetivo():
    assert isinstance(CorredorAuditorRojo(ObjetivoAgente()), CorredorAuditorRojo)
