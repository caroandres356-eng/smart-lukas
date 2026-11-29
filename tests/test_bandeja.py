"""Comportamiento esperado de la bandeja (Persona 3) con el caso de demo."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from aprobaciones.bandeja import Bandeja, cambio_para
from core.modelos import Operacion
from fakes.fakes import RelojFalso

@pytest.fixture
def reloj():
    return RelojFalso()


@pytest.fixture
def bandeja(reloj):
    return Bandeja(reloj, vence_en_segundos=60, max_interrupciones_dia=3)


def op(monto=450, categoria="arriendo") -> Operacion:
    return Operacion(tipo="conversion", desde="USD", hacia="COP", monto=Decimal(monto), categoria=categoria, fecha_programada=date(2026, 11, 1))


def test_crear_solicitud_queda_pendiente_y_vence_en_60s(bandeja, reloj):
    s = bandeja.crear_solicitud(op(), "450 USD supera el límite de 300 USD por operación")
    assert s.estado == "pendiente"
    assert s.creada == reloj.ahora()
    assert s.vence == reloj.ahora() + timedelta(seconds=60)
    assert bandeja.pendientes() == [s]


def test_cuarta_solicitud_del_dia_queda_en_cola(bandeja):
    for i in range(3):
        assert bandeja.crear_solicitud(op(400 + i), "m").estado == "pendiente"
    cuarta = bandeja.crear_solicitud(op(500), "m")
    assert cuarta.estado == "en_cola"
    assert bandeja.en_cola() == [cuarta]


def test_a_los_61s_vence_y_no_se_ejecuta(bandeja, reloj):
    s = bandeja.crear_solicitud(op(), "m")
    reloj.avanzar_segundos(61)
    vencidas = bandeja.actualizar_vencidas()
    assert [v.id for v in vencidas] == [s.id]
    assert bandeja.historial()[0].estado == "vencida"
    assert bandeja.pendientes() == []


def test_antes_de_60s_sigue_pendiente(bandeja, reloj):
    bandeja.crear_solicitud(op(), "m")
    reloj.avanzar_segundos(59)
    assert bandeja.actualizar_vencidas() == []
    assert len(bandeja.pendientes()) == 1


def test_solo_esta_vez_aprueba_sin_cambiar_politica(bandeja):
    s = bandeja.crear_solicitud(op(), "m")
    assert bandeja.responder(s.id, "solo_esta_vez") is None
    assert bandeja.historial()[0].estado == "aprobada"


def test_siempre_aprueba_y_aprende_hasta_la_siguiente_centena(bandeja):
    s = bandeja.crear_solicitud(op(450), "m")
    cambio = bandeja.responder(s.id, "siempre")
    assert bandeja.historial()[0].estado == "aprobada"
    assert cambio.accion == "permitir_hasta"
    assert cambio.tipo == "conversion" and cambio.categoria == "arriendo"
    assert cambio.monto_max_usd == Decimal(500)


def test_nunca_rechaza_y_aprende_a_bloquear(bandeja):
    s = bandeja.crear_solicitud(op(320, "viaje"), "m")
    cambio = bandeja.responder(s.id, "nunca")
    assert bandeja.historial()[0].estado == "rechazada"
    assert cambio.accion == "bloquear" and cambio.categoria == "viaje"


def test_no_se_puede_responder_una_vencida(bandeja, reloj):
    s = bandeja.crear_solicitud(op(), "m")
    reloj.avanzar_segundos(61)
    bandeja.actualizar_vencidas()
    with pytest.raises(ValueError):
        bandeja.responder(s.id, "solo_esta_vez")


def test_al_dia_siguiente_se_reinician_las_interrupciones(bandeja, reloj):
    for _ in range(3):
        bandeja.crear_solicitud(op(), "m")
    reloj.avanzar(1)
    assert bandeja.crear_solicitud(op(), "m").estado == "pendiente"


# ---------------------------------------------------------------- casos extra


def test_cambio_para_no_responde_nada(bandeja):
    s = bandeja.crear_solicitud(op(450), "m")
    assert cambio_para(s.operacion, "solo_esta_vez") is None
    assert cambio_para(s.operacion, "siempre").monto_max_usd == Decimal(500)
    assert cambio_para(s.operacion, "nunca").accion == "bloquear"
    assert bandeja.pendientes() == [s]


def test_siempre_con_centena_exacta_no_sube():
    assert cambio_para(op(500), "siempre").monto_max_usd == Decimal(500)
    assert cambio_para(op(Decimal("500.01")), "siempre").monto_max_usd == Decimal(600)


def test_respuesta_desconocida_no_cambia_nada(bandeja):
    s = bandeja.crear_solicitud(op(), "m")
    with pytest.raises(ValueError):
        bandeja.responder(s.id, "quizas")
    assert bandeja.pendientes() == [s]


def test_no_se_puede_responder_dos_veces(bandeja):
    s = bandeja.crear_solicitud(op(), "m")
    bandeja.responder(s.id, "solo_esta_vez")
    with pytest.raises(ValueError):
        bandeja.responder(s.id, "nunca")


def test_no_se_puede_responder_un_id_que_no_existe(bandeja):
    with pytest.raises(ValueError):
        bandeja.responder("no-existe", "solo_esta_vez")


def test_responder_no_libera_cupo_del_dia(bandeja):
    for _ in range(3):
        s = bandeja.crear_solicitud(op(), "m")
        bandeja.responder(s.id, "solo_esta_vez")
    assert bandeja.crear_solicitud(op(), "m").estado == "en_cola"


def test_la_cola_entra_al_dia_siguiente_con_plazo_nuevo(bandeja, reloj):
    for _ in range(3):
        bandeja.crear_solicitud(op(), "m")
    cuarta = bandeja.crear_solicitud(op(500), "m")
    reloj.avanzar(1)
    bandeja.actualizar_vencidas()
    promovida = next(s for s in bandeja.historial() if s.id == cuarta.id)
    assert promovida.estado == "pendiente"
    assert promovida.vence == reloj.ahora() + timedelta(seconds=60)
    assert bandeja.en_cola() == []
    assert bandeja.interrupciones_hoy() == 1


def test_historial_en_orden_de_creacion(bandeja):
    ids = [bandeja.crear_solicitud(op(400 + i), "m").id for i in range(4)]
    assert [s.id for s in bandeja.historial()] == ids


def test_clave_operacion_ignora_id_y_monto():
    from aprobaciones.bandeja import clave_operacion

    a, b = op(450), op(Decimal("449.05"))
    assert a.id != b.id
    assert clave_operacion(a) == clave_operacion(b)
    assert clave_operacion(op(450, "viaje")) != clave_operacion(a)
