"""Tests de 9.1: redes y contactos reales en el Contexto del agente (sin red, con fakes)."""
from almacen.cifrado import generar_llave
from almacen.repositorio import crear_repositorio
from banco.belo_simulado import BeloSimulado
from servidor import conectar
from servidor.conectar import armar_conexion_belo


class _Banco:
    def __init__(self):
        self.s, self.llamadas = BeloSimulado(), 0

    def redes_transferencia(self, m):
        self.llamadas += 1
        return self.s._belo_get_transfer_networks(m)

    def contactos(self):
        return self.s._belo_list_contacts()


def test_redes_y_conocidos_desde_el_banco_y_cache():
    conectar._CACHE_REDES.clear()
    b = _Banco()
    redes, conocidos = conectar._cargar_redes_y_conocidos(b, 1, "simulado", lambda: 0.0)
    assert {r.nombre for r in redes if r.activo == "USDC"} == {"TRON", "POLYGON", "ETHEREUM", "BASE"}
    assert all(r.fuente == "simulado" for r in redes)
    assert any(c.nombre == "Wallet propia" and c.direccion == "0xSIMULADA" for c in conocidos)
    n = b.llamadas
    conectar._cargar_redes_y_conocidos(b, 1, "simulado", lambda: 10.0)
    assert b.llamadas == n  # caché vigente
    conectar._cargar_redes_y_conocidos(b, 1, "simulado", lambda: 500.0)
    assert b.llamadas == 2 * n  # venció


def test_si_belo_falla_quedan_vacios():
    conectar._CACHE_REDES.clear()

    class Roto:
        def redes_transferencia(self, m):
            raise RuntimeError("x")

        def contactos(self):
            raise RuntimeError("x")

    assert conectar._cargar_redes_y_conocidos(Roto(), 2, "belo") == ([], [])


def test_herramientas_simuladas_traen_redes_y_comparar_funciona():
    conectar._CACHE_REDES.clear()
    repo = crear_repositorio("sqlite:///:memory:", llave=generar_llave())
    h = armar_conexion_belo({"BANCO_MODO": "simulado"}, repo).crear_herramientas(1)
    assert h.ctx.redes and h.ctx.conocidos
    assert h.ejecutar("comparar_redes", {"activo": "USDC"})["eleccion"]["red"]["nombre"] == "BASE"
