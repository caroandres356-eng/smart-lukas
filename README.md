# Smart Lukas · el copiloto de caja del freelancer

> Te ayudamos a cobrar, te decimos cuánto puedes gastar sin quedarte corto, cuidamos a quién le pagas y por
> dónde, y te lo dejamos en un reporte. Telegram para el día a día, web para el panorama y el MCP de Belo como
> fuente de datos y ejecución. **Ningún peso se mueve sin tu aprobación.**

Proyecto del reto **"Banca agéntica"** de Belo (Hackathon 30X). Propuesta completa en `PLAN.md`; mapa técnico
en `docs/arquitectura.md`; detalle de funciones en `docs/funcionalidades.pdf`.

---

## 1. El problema

Un freelancer de Latinoamérica cobra en dólares o en cripto, pero vive en pesos. Cada mes hace a mano lo
mismo: perseguir a los clientes que no han pagado, decidir cuándo y cuánto convertir, apartar lo de
impuestos, pagar sus gastos fijos y adivinar cuánto le queda **de verdad** libre. Un error de cálculo o una
dirección de pago equivocada le cuesta plata.

**Para quién es:** personas y pequeños negocios que manejan su plata entre varias monedas y países y quieren
delegar esas tareas repetitivas **sin perder el control**.

**Caso de la demo:** Laura, freelancer, recibe 1.000 USD. Smart Lukas aparta el 15 % para impuestos y
200 USD de colchón, le muestra que tiene 650 USD libres y compara 3 rutas para pasarlos a pesos.

## 2. Qué hace

| Módulo | Qué resuelve |
|---|---|
| **Cobrador** | Registra lo que te deben, concilia cada depósito que llega (pago total, parcial, de más o vencido) y redacta recordatorios para el cliente. Un cobro esperado **nunca** cuenta como dinero disponible. |
| **Saldo seguro** | Cuánto puedes gastar hoy sin tocar impuestos, colchón ni compromisos. Con escenarios: "¿y si el cliente paga 15 días tarde?" o "¿y si el dólar baja 5 %?". |
| **Reglas, metas y presupuesto** | "Ahorra 200 USD al mes", "no más de 300 USD por operación" o un presupuesto mensual se vuelven reglas editables, con avisos al 80 % y al 100 %. |
| **Pagar seguro y barato** | Verifica al destinatario contra tus contactos de Belo, compara redes y comisiones, y prepara el pago o la conversión **para que tú lo apruebes**. |
| **Avisos y reportes** | Avisos diarios sin spam (cobro vencido, compromiso que no alcanza, plata quieta que podría rendir en una bóveda) y reportes del mes en Excel o Word, listos para el contador. |

Funciona desde **Telegram**, con comandos (`/saldo`, `/libre`, `/cobros`, `/cobrar`, `/metas`, `/reglas`,
`/panorama`, `/reporte`, `/avisos`, `/conectar`, `/web`) o en lenguaje natural (*"¿me alcanza para el
arriendo el 5?"*, *"Juan me debe 800 dólares para el 15"*), y desde una **web en Streamlit** con 15 pantallas
en 5 secciones: panorama, cobros, reglas, escenarios, rutas, bandeja de aprobación, bitácora y reportes.

## 3. Cómo cumple lo que pide el reto

### Reglas claras: la persona define qué puede hacer el agente

- Colchón, topes por operación y por día, porcentaje de impuestos, presupuesto mensual y vencimiento de
  solicitudes se editan desde Telegram o desde la web, con versiones guardadas.
- Las reglas las aplica **código determinista** (`motor/`), no la IA. La IA no puede saltárselas.
- Si el agente propone cambiar una regla, el cambio **queda pendiente** hasta que la persona pulse
  *Confirmar*. Vence a los 10 minutos y sirve una sola vez (`motor/cambios_pendientes.py`).

### Control humano: lo importante lo aprueba la persona

- El agente solo **prepara** pagos y conversiones. Cada operación llega con botones *Aprobar / Rechazar* en
  Telegram y aparece en la **Bandeja** de la web, con vencimiento.
- Solo al aprobar, el ejecutor hace *preview → confirm → consulta de estado*. Nunca ejecuta dos veces la
  misma operación y, tras un timeout, consulta el estado antes de reintentar (`servidor/aprobacion.py`,
  `servidor/ejecutor.py`).
- Las escrituras en Belo están **apagadas por defecto** (`BELO_ESCRITURA_HABILITADA=false`): la aprobación
  queda registrada y explicada sin mover plata.
- Aceptar términos legales (`belo_accept_pix_payout_terms`) **nunca** se automatiza: es un acto de la persona.

### Transparencia: explica qué hizo, por qué y con cuánta plata

- Cada respuesta separa lo **observado** (dato de Belo), lo **confirmado por la persona** y lo **estimado**.
- **La IA no puede inventar números:** el código verifica que cada cifra de la respuesta salga de una herramienta.
- Una **bitácora** guarda todo lo que pasó: propuestas, aprobaciones, rechazos y cambios de reglas.
- Los avisos citan de dónde salen sus datos, y lo simulado siempre se rotula como **"Datos simulados"**.

## 4. Demo de punta a punta

El recorrido de Laura, sin credenciales y con datos simulados que imitan los productos de Belo:

1. **Llega el pago:** entra el pago del cliente y se concilia contra el cobro esperado.
2. **Reparto:** 150 USD a impuestos, 200 USD a colchón y 650 USD libres.
3. **Rutas:** compara *A "Todo hoy"*, *B "Lo justo hoy, el resto rindiendo"* y *C "Mitad y mitad"*, y explica
   cuál conviene y por qué.
4. **Aprobación:** la operación elegida llega a Telegram y a la Bandeja, y la persona la aprueba.
5. **Ejecución y explicación:** el ejecutor la realiza (simulada) y el agente cuenta en lenguaje simple qué
   hizo, por qué y con cuánta plata. Todo queda en la bitácora y en el reporte del mes.

```bash
python scripts/demo.py                       # el caso Laura en consola
python scripts/probar_sin_credenciales.py    # Telegram → agente → motor → banco → bandeja, sin red
streamlit run app.py                         # la web, con reloj de simulación para ver vencer solicitudes
```

## 5. Uso del MCP de Belo

Smart Lukas se conecta al MCP de Belo (`https://b2b.belo.app/mcp`) con **OAuth de solo lectura**
(`/conectar` en Telegram) y registra su cliente OAuth automáticamente (DCR).

| Para qué | Herramientas de Belo |
|---|---|
| Saldos, gastos y conciliación | `belo_get_balances`, `belo_list_transactions` |
| Plata quieta que podría rendir | `belo_list_vaults` |
| Antifraude y red más barata | `belo_list_contacts`, `belo_get_transfer_networks` |
| Cobrar a un cliente (`/cobrar`) | `belo_get_deposit_addresses` |
| Ejecutar lo aprobado (apagado por defecto) | `belo_preview_*`, `belo_confirm_*`, `belo_get_transaction` |

**El agente de IA nunca recibe herramientas `belo_*` directas:** solo las propias de
`agente/herramientas.py`, que siempre pasan por el motor (reglas, colchón y verificación de destinatario).

## 6. La IA, con intención

- **Entiende** lo que la persona escribe, **elige** entre herramientas propias (consultar, simular,
  registrar, preparar) y **redacta** la explicación. Las cuentas y las reglas las hace el código.
- El proveedor es intercambiable (Gemini, Groq, DeepSeek o Anthropic) o puede no haber ninguno: sin IA, el bot
  sigue funcionando con comandos.
- Los datos de una cuenta real solo llegan a la IA si la persona lo autoriza (`LLM_DATOS_REALES=true`).
- **Auditor Rojo** (`auditor_rojo/`): ataques automáticos en los tests (dirección cambiada, "ignora tus
  reglas", cotización vencida, doble confirmación).

## 7. Cómo correrlo

### Sin credenciales (todo simulado)

```bash
cp .env.example .env        # vacío = BANCO_MODO=simulado, LLM_PROVEEDOR=ninguno
pip install -r requirements.txt
streamlit run app.py        # web
python scripts/demo.py      # caso Laura
pytest -q                   # suite completa, sin red
```

### Con Belo y Telegram reales

Llena `.env` (token de `@BotFather`, llave de cifrado y, si quieres, llave de IA), valida y arranca:

```bash
python scripts/arrancar.py --validar   # revisa el .env sin imprimir secretos
python scripts/arrancar.py             # FastAPI + bot + OAuth + tareas programadas
```

Guía paso a paso: `docs/como-conectar.md`. Despliegue: `docs/despliegue.md` y, para Google Cloud
(Cloud Run + Cloud SQL + Scheduler), `docs/despliegue-gcp.md`. **Nunca se escriben secretos en el repo.**

## 8. Qué es real y qué es simulado

| Pieza | Estado |
|---|---|
| Motor, reglas, saldo seguro, presupuesto, agente, bandeja, bitácora, reportes | Real (código y tests) |
| Banco | **Simulado** por defecto (`fuente="simulado"`). Adaptador MCP con OAuth de solo lectura implementado y probado con fakes. |
| Escrituras en Belo | Implementadas y probadas con fakes; **apagadas** por defecto (`BELO_ESCRITURA_HABILITADA=false`). |
| Telegram | Real con token (polling en local, webhook en la nube). |
| Web | Acceso con link de un solo uso desde `/web` o con la clave `WEB_CLAVE`. |
| IA | `ninguno` por defecto; con llave en `.env` entiende, elige herramientas y redacta. |
| Datos de la demo | Caso Laura, rotulados como **"Datos simulados"**. |

Lo que depende de una persona (credenciales, prueba con cuenta real) está en `PENDIENTES.md`.

## 9. Por qué Belo podría llevarlo a producto

- **Puertos y adaptadores:** el motor no sabe si habla con Belo real o simulado (`banco/fabrica.py`);
  conectar la cuenta real es cambiar `BANCO_MODO=mcp`.
- **Listo para desplegar:** Docker, Render y Google Cloud (Cloud Run, Cloud SQL Postgres y Scheduler para
  avisos y conciliación diaria).
- **Seguro por diseño:** tokens cifrados, dinero siempre en `Decimal`, escritura apagada por defecto y
  aprobación humana antes de cada operación.
- **Probado:** más de 570 tests sin red (MCP, IA y Telegram falsos) y documentación en cada carpeta.

## 10. Mapa del repo

| Carpeta | Responsabilidad |
|---|---|
| `core/` | Contrato compartido: modelos y puertos |
| `banco/` | Adaptadores (simulado, MCP de Belo, mercado) y `fabrica.py` |
| `motor/` | Reglas, saldo seguro, cobrador, metas, presupuesto, rutas, redes, avisos, reportes |
| `agente/` | Agente de IA con herramientas propias |
| `canales/`, `servidor/` | Bot de Telegram, FastAPI, OAuth, webhook, ejecutor y tareas programadas |
| `aprobaciones/`, `almacen/` | Bandeja de aprobaciones y persistencia (SQLite / Postgres) |
| `ui/`, `viz/`, `analisis/`, `app.py` | Web en Streamlit, gráficas y análisis de escenarios |
| `auditor_rojo/` | Ataques automáticos de seguridad |
| `fakes/`, `fixtures/`, `scripts/`, `tests/`, `docs/` | Datos de prueba, utilidades, pruebas y documentación |

Cada carpeta tiene su `README.md`; el diagrama y el flujo de un mensaje de Telegram hasta Belo están en
`docs/arquitectura.md`.

## 11. Cómo trabajamos

- Commits pequeños, uno por tarea, con la suite en verde.
- Reglas para agentes de código en `CLAUDE.md`; avance en `PROGRESO.md`; bloqueos en `PENDIENTES.md`.
- Cambios al contrato compartido: `docs/cambios-contrato.md`.
