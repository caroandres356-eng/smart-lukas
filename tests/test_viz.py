"""Pruebas de las gráficas (Persona 3): datos de ejemplo de fakes/, sin Streamlit."""

import subprocess
import sys
from decimal import Decimal
from html import escape

import plotly.graph_objects as go
import pytest

from fakes import fakes
from motor.decisor import proponer
from motor.rutas import RUTA_A
from viz import estilo
from viz.evolucion import grafica_evolucion, serie_pesos
from viz.reparto import grafica_reparto
from viz.rutas import grafica_rutas


@pytest.fixture
def propuesta():
    return fakes.cargar_propuesta_ejemplo()


@pytest.fixture
def politica():
    return fakes.cargar_politica_ejemplo()


@pytest.fixture
def historico():
    return fakes.cargar_cotizaciones_ejemplo()


@pytest.fixture
def figuras(propuesta, politica, historico):
    return [
        grafica_rutas(propuesta),
        grafica_reparto(fakes.cargar_ingreso_ejemplo(), politica),
        grafica_evolucion(propuesta, historico, politica),
    ]


# --------------------------------------------------------------------------- generales


def test_viz_no_importa_streamlit():
    codigo = (
        "import sys; import viz.rutas, viz.reparto, viz.evolucion, viz.flujo, viz.evolucion_echarts, ui.calendario; "
        "sys.exit(1 if 'streamlit' in sys.modules else 0)"
    )
    assert subprocess.run([sys.executable, "-c", codigo]).returncode == 0


def test_todas_son_figuras_con_rotulo_de_datos_simulados(figuras):
    for fig in figuras:
        assert isinstance(fig, go.Figure)
        assert estilo.ROTULO_SIMULADO in fig.layout.title.text


def test_formato_de_pesos():
    assert estilo.pesos(Decimal("2612480")) == "$2.612.480"
    assert estilo.pesos_con_signo(Decimal("6949")) == "+$6.949"
    assert estilo.pesos_con_signo(Decimal("-1200")) == "-$1.200"
    assert estilo.pesos_con_signo(Decimal("0")) == "$0"


# --------------------------------------------------------------------------- rutas


def test_rutas_verde_solo_en_la_elegida(propuesta):
    barra = grafica_rutas(propuesta).data[0]
    assert len(barra.x) == 3
    colores = list(barra.marker.color)
    elegida = [r.nombre for r in propuesta.rutas].index(propuesta.elegida)
    assert colores[elegida] == estilo.VERDE
    assert colores.count(estilo.VERDE) == 1


def test_rutas_muestran_el_ahorro_del_motor(propuesta):
    fig = grafica_rutas(propuesta)
    barra = fig.data[0]
    elegida = [r.nombre for r in propuesta.rutas].index(propuesta.elegida)
    assert barra.x[elegida] == pytest.approx(float(propuesta.ahorro_cop))
    assert estilo.pesos(propuesta.ahorro_cop) in fig.layout.title.text
    assert barra.x[[r.nombre for r in propuesta.rutas].index(RUTA_A)] == 0


def test_rutas_con_la_propuesta_del_motor(politica):
    prop = proponer(fakes.cargar_ingreso_ejemplo(), fakes.BancoFalso(), fakes.MercadoFalso(), fakes.RelojFalso(), politica)
    fig = grafica_rutas(prop)
    assert estilo.pesos(prop.ahorro_cop) in fig.layout.title.text


# --------------------------------------------------------------------------- reparto


def test_reparto_150_200_650(politica):
    fig = grafica_reparto(fakes.cargar_ingreso_ejemplo(), politica)
    assert [t.name for t in fig.data] == ["Impuestos", "Colchón", "Disponible para decidir"]
    assert [t.x[0] for t in fig.data] == [150, 200, 650]
    assert fig.data[-1].marker.color == estilo.VERDE


# --------------------------------------------------------------------------- evolución


def test_evolucion_termina_en_cop_final_y_no_baja(propuesta, historico):
    for ruta in propuesta.rutas:
        serie = serie_pesos(ruta, historico)
        assert len(serie) == 30
        valores = [v for _, v in serie]
        assert valores == sorted(valores)
        assert abs(valores[-1] - ruta.cop_final) <= 1


def test_evolucion_una_linea_por_ruta_y_elegida_en_verde(propuesta, historico, politica):
    fig = grafica_evolucion(propuesta, historico, politica)
    lineas = [t for t in fig.data if t.mode == "lines"]
    assert len(lineas) == 3
    verdes = [t for t in lineas if t.line.color == estilo.VERDE]
    assert len(verdes) == 1 and propuesta.elegida in verdes[0].name


# --------------------------------------------------------------------------- Panel (ECharts y calendario)


@pytest.fixture
def propuesta_motor(politica):
    return proponer(fakes.cargar_ingreso_ejemplo(), fakes.BancoFalso(), fakes.MercadoFalso(), fakes.RelojFalso(), politica)


def test_flujo_cuadra_con_las_reservas_del_motor(propuesta_motor, politica):
    from motor.rutas import calcular_reservas
    from viz.flujo import destinos, opciones_flujo

    reservas = calcular_reservas(propuesta_motor.ingreso, politica)
    assert sum(m for m, _ in destinos(propuesta_motor).values()) == reservas.disponible_usd

    sankey = opciones_flujo(propuesta_motor, politica)["series"][0]
    desde_pago = sum(e["value"] for e in sankey["links"] if e["source"].startswith("Pago"))
    assert desde_pago == pytest.approx(float(propuesta_motor.ingreso.monto))


def test_minimo_para_gastos_sigue_la_politica(politica, historico):
    from viz.evolucion_echarts import minimo_gastos

    minimo = minimo_gastos(politica, historico)
    assert len(minimo) == 30
    assert minimo[0] is None  # antes del arriendo (día 5) no hay que pagar nada
    assert minimo[4] == Decimal("1800000")  # día 5: arriendo
    assert minimo[9] == Decimal("1920000")  # día 10: arriendo + internet


def test_evolucion_echarts_marca_el_faltante_de_la_ruta_no_valida(propuesta_motor, historico, politica):
    from viz.evolucion_echarts import opciones_evolucion

    opciones = opciones_evolucion(propuesta_motor, historico, politica)
    invalidas = [r for r in propuesta_motor.rutas if not r.valida]
    pilas = {s.get("stack") for s in opciones["series"] if s.get("stack")}
    assert pilas == {f"falta-{estilo.LETRAS[r.nombre]}" for r in invalidas}
    elegida = next(s for s in opciones["series"] if s.get("name", "").endswith(propuesta_motor.elegida))
    assert elegida["data"][-1] == pytest.approx(float(propuesta_motor.ruta_elegida().cop_final), abs=1)


def test_calendario_una_ficha_por_operacion(propuesta_motor, politica):
    from ui.calendario import html_calendario, resumen

    html = html_calendario(propuesta_motor, politica, propuesta_motor.ingreso.fecha)
    assert html.count("class='chip ") == len(propuesta_motor.veredictos)
    # Cada operación trae su nube de detalle (tooltip) con la regla aplicada.
    assert html.count("class='tip'") == len(propuesta_motor.veredictos)
    for v in propuesta_motor.veredictos:
        assert escape(v.motivo) in html
    assert html.count("class='evt'") == len(politica.gastos_fijos)
    conteo = resumen(propuesta_motor)
    assert conteo["auto"] + conteo["requiere_aprobacion"] + conteo["bloqueada"] == conteo["total"]


def test_momento_de_cada_operacion_segun_el_reloj(propuesta_motor):
    from datetime import timedelta

    from ui.calendario import momento

    dia_pago = propuesta_motor.ingreso.fecha
    arriendo = next(v for v in propuesta_motor.veredictos if v.estado == "requiere_aprobacion")
    automatica = next(v for v in propuesta_motor.veredictos if v.estado == "auto" and v.operacion.fecha_programada == dia_pago)
    assert momento(automatica, dia_pago) == ("hoy", "Hoy")
    assert momento(automatica, dia_pago - timedelta(days=1))[0] == "prog"
    assert momento(automatica, dia_pago + timedelta(days=1)) == ("hecha", "Hecha")
    # Sin permiso y con la fecha pasada, no se ejecuta (regla de la bandeja).
    assert momento(arriendo, dia_pago + timedelta(days=1))[0] == "nohecha"


# --------------------------------------------------------------------------- escenarios (curva ECharts)


@pytest.fixture
def curva_motor():
    from analisis.escenarios import curva
    return curva(fakes.cargar_ingreso_ejemplo(), fakes.cargar_cotizaciones_ejemplo(),
                 fakes.cargar_rendimiento_ejemplo(), fakes.cargar_politica_ejemplo())


def _serie(opciones, letra):
    return next(s for s in opciones["series"] if s["name"].startswith(letra + " ·"))


def test_curva_marca_el_equilibrio_en_cero_y_al_usuario(curva_motor):
    from motor.rutas import RUTA_B
    from viz.escenarios_echarts import opciones_curva
    op = opciones_curva(curva_motor, RUTA_B, Decimal("1.67"), Decimal(3))
    b = _serie(op, "B")
    coords = [p["coord"] for p in b["markPoint"]["data"]]
    assert [-1.67, 0] in coords  # el equilibrio: B cruza «Todo hoy»
    assert coords[-1][0] == 3.0  # la posición del control
    assert b["lineStyle"]["color"] == estilo.VERDE and b["lineStyle"]["width"] > _serie(op, "C")["lineStyle"]["width"]
    assert {"xAxis": 3.0} .items() <= b["markLine"]["data"][1].items()


def test_curva_diferencias_salen_del_motor(curva_motor):
    from motor.rutas import RUTA_B
    from viz.escenarios_echarts import diferencias, opciones_curva
    op = opciones_curva(curva_motor, RUTA_B, None, Decimal(0))
    datos_b = _serie(op, "B")["data"]
    assert [d[1] for d in datos_b] == [float(d) for _, d in diferencias(curva_motor, RUTA_B)]
    assert len(datos_b) == 21
    # Sin equilibrio solo queda el punto del usuario; C nunca cubre los gastos: punteada y rotulada.
    assert len(_serie(op, "B")["markPoint"]["data"]) == 1
    c = _serie(op, "C")
    assert c["lineStyle"]["type"] == "dashed" and "no cubre tus gastos" in c["name"]


# --------------------------------------------------------------------------- saldo libre (ECharts)


def _saldo_laura():
    from datetime import date

    from core.modelos import CobroEsperado, Compromiso
    from motor.saldo_seguro import calcular_saldo_seguro
    hoy = date(2026, 12, 1)
    comp = [Compromiso(nombre="Arriendo", monto=Decimal("350"), activo="USDC", fecha=date(2026, 12, 5)),
            Compromiso(nombre="Equipo", monto=Decimal("500"), activo="USDC", fecha=date(2026, 12, 15))]
    cob = [CobroEsperado(cliente="Acme", monto=Decimal("500"), activo="USDC", fecha_esperada=date(2026, 12, 20))]
    ss = calcular_saldo_seguro({"USDC": Decimal("1000")}, comp, cob, hoy, colchon_usd=Decimal("200"))
    return ss, hoy, comp, cob


def test_saldo_dibuja_la_linea_del_motor_y_el_tramo_bajo_el_colchon():
    from viz.saldo import opciones_saldo, tramos_descubiertos
    ss, hoy, comp, cob = _saldo_laura()
    op = opciones_saldo(ss, hoy, comp, cob)
    linea = op["series"][0]["data"]
    assert linea[0] == ["2026-12-01", 1000.0]  # arranca en lo observado
    assert [v for _, v in linea[1:3]] == [float(p.saldo_usd) for p in ss.linea]  # escalones del motor
    assert tramos_descubiertos(ss) == [(ss.primer_descubierto, ss.horizonte_hasta)]
    assert op["series"][0]["markArea"]["data"][0][0]["xAxis"] == "2026-12-15"
    assert op["series"][0]["markLine"]["data"][0]["yAxis"] == 200.0
    assert any("Arriendo" in m["name"] for m in op["series"][0]["markPoint"]["data"])


def test_saldo_el_cobro_es_estimado_y_no_se_suma_a_la_linea():
    from viz.saldo import opciones_saldo
    ss, hoy, comp, cob = _saldo_laura()
    op = opciones_saldo(ss, hoy, comp, cob)
    assert max(v for _, v in op["series"][0]["data"]) == 1000.0  # el cobro de 500 no sube la línea
    marcas = [m for m in op["series"][0]["markLine"]["data"] if "xAxis" in m]
    assert marcas[0]["xAxis"] == "2026-12-20" and "estimado" in marcas[0]["label"]["formatter"]
    # Todas las series llevan datos (una serie vacía con marcas rompe ECharts en el navegador).
    assert all(s["data"] for s in op["series"])


# --------------------------------------------------------------------------- rutas (ECharts)


def test_rutas_echarts_diferencias_del_motor_y_elegida_resaltada(propuesta_motor):
    from viz.rutas_echarts import opciones_rutas, titulo_rutas
    op = opciones_rutas(propuesta_motor)
    barras = {b["name"]: b for b in op["series"][0]["data"]}
    todo_hoy = next(r for r in propuesta_motor.rutas if r.nombre == RUTA_A)
    assert barras[RUTA_A]["value"] == 0.0  # «Todo hoy» es la referencia: la barra empieza en $0
    assert barras[propuesta_motor.elegida]["value"] == float(propuesta_motor.ahorro_cop)
    assert "✓ elegida" in barras[propuesta_motor.elegida]["label"]["formatter"]
    for r in propuesta_motor.rutas:
        if r.nombre not in (RUTA_A, propuesta_motor.elegida):
            assert barras[r.nombre]["value"] == float(r.cop_final - todo_hoy.cop_final)
        assert ("decal" in barras[r.nombre]["itemStyle"]) == (not r.valida)  # rayas = no cubre los gastos
    assert estilo.pesos(propuesta_motor.ahorro_cop) in titulo_rutas(propuesta_motor)[0]


# --------------------------------------------------------------------------- redes y atraso (ECharts)


def test_redes_la_mas_barata_en_verde_y_en_orden():
    from motor.redes import elegir_red
    from ui.datos import REDES_EJEMPLO
    from viz.redes import opciones_redes
    e = elegir_red(REDES_EJEMPLO, "USDC", None)
    op = opciones_redes(e, "USDC")
    barras = op["series"][0]["data"]
    assert op["yAxis"]["data"] == [r.nombre for r in e.alternativas]
    assert [b["value"] for b in barras] == sorted(b["value"] for b in barras)
    verdes = [i for i, b in enumerate(barras) if b["itemStyle"]["color"] == estilo.VERDE]
    assert verdes == [op["yAxis"]["data"].index(e.red.nombre)]


def test_atraso_rosa_solo_si_baja_lo_libre_si_cobran():
    from viz.redes import opciones_atraso
    ss, *_ = _saldo_laura()
    menos = ss.model_copy(update={"libre_si_cobran_usd": ss.libre_si_cobran_usd - 500})
    assert opciones_atraso(ss, ss, 0)["series"][0]["data"][1]["itemStyle"]["color"] == estilo.VERDE
    op = opciones_atraso(ss, menos, 10)
    assert op["series"][0]["data"][1]["itemStyle"]["color"] != estilo.VERDE
    assert op["yAxis"]["data"] == ["Sin atraso", "Con 10 días"]


def test_saldo_sin_visualmap_y_tramo_rosa_bajo_el_colchon():
    # visualMap con eje de tiempo rompe ECharts en el navegador (reading 'coord'): no se usa.
    from viz.saldo import opciones_saldo
    ss, hoy, comp, cob = _saldo_laura()
    op = opciones_saldo(ss, hoy, comp, cob)
    assert "visualMap" not in op
    rosa = next(s for s in op["series"] if s["name"] == "Bajo el colchón")
    assert rosa["data"][0] == ["2026-12-15", 150.0] and rosa["data"][-1][0] == ss.horizonte_hasta.isoformat()
    assert all(v is None or v < 200 for _, v in rosa["data"])


def test_saldo_sin_tramos_descubiertos_no_agrega_serie_rosa():
    from datetime import date

    from motor.saldo_seguro import calcular_saldo_seguro
    from viz.saldo import opciones_saldo
    hoy = date(2026, 12, 1)
    ss = calcular_saldo_seguro({"USDC": Decimal("1000")}, [], [], hoy, colchon_usd=Decimal("200"))
    op = opciones_saldo(ss, hoy, [], [])
    assert [s["name"] for s in op["series"]] == ["Tu saldo (sin contar cobros)"]
    assert all(s["data"] for s in op["series"])
