from decimal import Decimal as D

from core.modelos import RedTransferencia
from motor.redes import Envio, comision_pagada_de_mas, elegir_red
from motor.verificador import Destinatario, verificar_destinatario

REDES = [
    RedTransferencia(nombre="ETH", activo="USDC", comision=D("5")),
    RedTransferencia(nombre="TRON", activo="USDC", comision=D("1")),
    RedTransferencia(nombre="POLY", activo="USDC", comision=D("0.5")),
    RedTransferencia(nombre="TRON", activo="USDT", comision=D("1")),
]


def test_elige_mas_barata():
    e = elegir_red(REDES, "USDC")
    assert e.red.nombre == "POLY"


def test_respeta_permitidas_y_limite():
    assert elegir_red(REDES, "USDC", permitidas=["ETH", "TRON"]).red.nombre == "TRON"
    e = elegir_red(REDES, "USDC", comision_maxima=D("0.1"))
    assert e.red is None and "límite" in e.motivo


def test_sin_redes():
    assert elegir_red(REDES, "COLt").red is None


def test_comision_de_mas():
    hist = [Envio(id="a", activo="USDC", red="ETH", comision=D("5")),
            Envio(id="b", activo="USDC", red="POLY", comision=D("0.5")),
            Envio(id="c", activo="USDT", red="TRON", comision=D("1"))]
    r = comision_pagada_de_mas(hist, REDES, "USDC")
    assert r.total == D("4.50") and r.envios_con_exceso == 1


K = [Destinatario(nombre="Ana", direccion="0xAAA", red="TRON")]


def test_verificador():
    assert verificar_destinatario(Destinatario(nombre="ana", direccion="0xaaa"), K).resultado == "APTO"
    assert verificar_destinatario(Destinatario(nombre="Luis", direccion="0xBBB"), K).resultado == "SOSPECHOSO"
    v = verificar_destinatario(Destinatario(nombre="Ana", direccion="0xCCC"), K)
    assert v.resultado == "BLOQUEADO" and "cambió" in v.motivo
    assert verificar_destinatario(Destinatario(nombre="Luis", direccion="0xBAD"), K, ["0xbad"]).resultado == "BLOQUEADO"
    assert verificar_destinatario(Destinatario(nombre="Luis", direccion="0xAAA"), K).resultado == "SOSPECHOSO"
