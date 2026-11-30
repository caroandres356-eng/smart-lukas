<div align="center">

# Smart Lukas

### El copiloto de caja del freelancer que cobra en dólares y vive en pesos

**Un asistente en Telegram para el día a día y un panel web para verlo y ajustarlo todo, conectados a tu cuenta de Belo**

![Reto](https://img.shields.io/badge/Reto-Banca%20ag%C3%A9ntica%20%C2%B7%20Belo-6c3cff?style=for-the-badge)
![MCP](https://img.shields.io/badge/Belo-MCP%20%2B%20OAuth-111111?style=for-the-badge)
![Tests](https://img.shields.io/badge/tests-580%2B%20sin%20red-2e7d32?style=for-the-badge)

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Telegram](https://img.shields.io/badge/Telegram-bot-26A5E4?logo=telegram&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-web-FF4B4B?logo=streamlit&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-servidor-009688?logo=fastapi&logoColor=white)
![Google Cloud](https://img.shields.io/badge/Google%20Cloud-Cloud%20Run-4285F4?logo=googlecloud&logoColor=white)

> **Ningún peso se mueve sin tu aprobación.** Las reglas y las cuentas las hace código determinista;
> la IA solo entiende, elige herramientas propias y te explica.

</div>

---

## El problema

Un freelancer en Latinoamérica cobra en **USD o cripto**, pero paga el arriendo en **pesos**. Cada mes hace
a mano lo mismo:

- Perseguir a los clientes que todavía no han pagado.
- Decidir **cuándo y cuánto** pasar a pesos.
- Apartar lo de impuestos y no gastárselo.
- Adivinar cuánto le queda **de verdad** libre.
- Pagar a una dirección que alguien cambió a última hora.

**Smart Lukas** hace ese trabajo por ti, con tus reglas, y te pide permiso antes de mover un solo peso.

---

## Dos canales, los mismos datos

Smart Lukas se usa de dos formas que trabajan sobre la misma cuenta y la misma información: lo que haces en una
se refleja en la otra.

| | **Asistente en Telegram** | **Panel web** |
|---|---|---|
| **Para qué** | La operación diaria, desde el celular | Ver el panorama completo y configurar tus reglas |
| **Cómo se usa** | Escribiendo en lenguaje natural, con botones y comandos | Pantallas visuales con gráficas, tablas y formularios |
| **Consultar** | Saldo, saldo libre, cobros, metas, presupuesto | Panel de inicio, evolución del saldo, calendario, flujo del dinero |
| **Decidir** | Simular escenarios, comparar redes, preparar pagos | Comparar rutas de conversión, escenarios del dólar, bandeja de aprobaciones |
| **Cambiar** | Reglas y presupuesto con confirmación por botón | Cobros, compromisos, metas, reglas y política, con historial de versiones |
| **Recibir** | Avisos diarios y reportes en Excel o Word en el chat | Descarga de reportes y bitácora de toda la actividad |
| **Acceso** | [`@smartlukas_bot`](https://t.me/smartlukas_bot) | Enlace personal con `/web` desde el bot |

---

## Preguntas que te responde

En Telegram le escribes como le escribirías a una persona:

| Tú le preguntas… | Smart Lukas… | Por debajo |
|---|---|---|
| *"¿Cuánto puedo gastar hoy?"* | Te da tu **saldo seguro**: lo que queda después de impuestos, colchón y compromisos. | `/libre` · `ver_saldo_seguro` |
| *"¿Me alcanza para el arriendo el 5?"* | Proyecta tus cobros y gastos y te dice si llegas, y con cuánto margen. | `ver_panorama` |
| *"¿Y si Juan me paga 15 días tarde?"* | Simula el atraso o una caída del dólar y te muestra cómo cambia tu caja. | `simular_escenario` |
| *"Juan me debe 800 dólares para el 15"* | Lo registra como cobro **esperado** (nunca como plata disponible) y lo concilia cuando llega. | `registrar_cobro` |
| *"¿Quién me debe plata?"* | Te lista cobros pendientes, vencidos o parciales, y te redacta el recordatorio. | `/cobros` · `redactar_recordatorio` |
| *"Págale 300 USDT a Ana"* | Verifica a Ana en tus contactos, revisa tus reglas y te deja el pago **listo para aprobar**. | `preparar_pago` |
| *"¿Por qué red me sale más barato enviar?"* | Compara redes y comisiones reales de Belo. | `comparar_redes` |
| *"Quiero ahorrar 200 USD al mes"* | Crea la meta, te dice si es posible y de dónde saldría. | `crear_meta` |
| *"¿Cómo voy con el presupuesto?"* | Gastado del mes vs tu tope, con aviso al 80 % y al 100 %. | `ver_presupuesto` |
| *"Mándame el reporte de noviembre en Excel"* | Te envía el Excel (5 hojas) o el Word, listo para el contador. | `/reporte` · `generar_reporte` |

> Sin llave de IA el bot igual funciona con comandos: `/saldo` `/libre` `/cobros` `/cobrar` `/metas`
> `/reglas` `/panorama` `/reporte` `/avisos` `/conectar` `/web`.

---

## El panel web

Donde ves todo de un vistazo y ajustas cómo trabaja Smart Lukas. Se organiza en cinco secciones:

| Sección | Pantallas | Qué puedes hacer |
|---|---|---|
| **Inicio** | Panel · Saldo libre | Ver tu situación del mes: lo observado en Belo, lo comprometido y lo libre, con su proyección a fin de mes |
| **Tu pago** | Llega el pago · Rutas · Escenarios | Ver cómo se reparte un pago, comparar las rutas para pasar a pesos y simular atrasos o cambios del dólar |
| **Agente** | Bandeja · Operaciones · Cierre · Bitácora | Aprobar o rechazar lo que propone el agente, revisar cada operación con su motivo y el cierre del mes |
| **Tu plata** | Cobros · Compromisos y metas · Pagos y redes | Registrar y editar lo que te deben, lo que debes pagar y tus metas; elegir la red más barata |
| **Reglas y ajustes** | Política · Reglas · Reportes y ajustes | Cambiar colchón, topes, impuestos, presupuesto y gastos fijos; descargar reportes y gestionar avisos |

Las reglas que cambies aquí son las mismas que usa el bot, con la misma validación, y cada cambio guarda una
versión nueva. Para entrar, escribe `/web` en el bot y abre el enlace personal que te envía.

---

## El caso de Laura: llegan 1.000 USD

Laura es freelancer y le acaban de pagar 1.000 USD. Sus reglas: **15 % para impuestos**, **200 USD de
colchón** (reserva de seguridad) y dos gastos fijos en pesos: **arriendo de $1.800.000 el día 5** e **internet de $120.000 el día 10**.
Con eso, Smart Lukas reparte el pago así:

```mermaid
sankey-beta
"Pago del cliente","Impuestos 15 %",150
"Pago del cliente","Reserva de seguridad",200
"Pago del cliente","Libre para usar",650
"Libre para usar","Arriendo",449.05
"Libre para usar","Internet",29.94
"Libre para usar","Rindiendo en USDT",171.01
```

<sub>Datos simulados del caso de la demo, calculados por `motor.decisor.proponer`. Montos en USD; la parte
libre sigue la ruta B, la recomendada.</sub>

### Tres rutas para pasar a pesos

El motor compara tres formas de convertir los 650 USD libres, **descarta las que no cubren tus gastos fijos**
y te recomienda una, explicando por qué:

| Ruta | Qué hace | Pesos al final | Veredicto |
|---|---|--:|---|
| **A · Todo hoy** | Convierte todo lo disponible hoy. | $2.605.532 | Válida |
| **B · Lo justo hoy, el resto rindiendo** | Convierte hoy solo los gastos fijos; el resto rinde en USDT y se convierte en 4 tramos semanales. | **$2.612.508** | **Recomendada: $6.976 más que A (estimado)** |
| **C · Mitad y mitad** | Convierte la mitad hoy y la otra mitad en 14 días. | — | **Descartada:** no alcanza para el arriendo del día 5 (faltan $497.234) |

<sub>Datos simulados. Los $6.976 son una **estimación** con las cotizaciones de la demo, no una promesa: si
el dólar cambia, cambia el resultado. Por eso la pantalla **Escenarios** muestra qué pasa si el dólar sube,
se mantiene o baja.</sub>

### Qué se ejecuta solo y qué te pide permiso

Cada operación de la ruta B pasa por las reglas de Laura (máximo **300 USD por operación** y **500 USD por
día** en automático). Lo que se pasa del límite **espera su aprobación**:

```mermaid
timeline
    title Ruta B en noviembre (datos simulados)
    1 nov  : 150 USD a USDT, impuestos apartados (automático, movimiento interno)
           : 449,05 USD a pesos para el arriendo (PIDE APROBACIÓN, supera 300 USD)
           : 29,94 USD a pesos para el internet (automático)
           : 171,01 USD a USDT, a rendir (automático, movimiento interno)
    8 nov  : Tramo 1, 42,75 USDT a pesos (automático)
    15 nov : Tramo 2, 42,75 USDT a pesos (automático)
    22 nov : Tramo 3, 42,75 USDT a pesos (automático)
    29 nov : Tramo 4, 43,58 USDT a pesos (automático)
```

Cada decisión llega con su motivo, por ejemplo: *"449,05 USD supera tu límite de 300 USD por operación"* o
*"Dentro de tus límites: 29,94 USD de 300 USD por operación y 478,99 USD de 500 USD hoy"*.

---

## Cómo cumple lo que pide el reto

<table>
<tr>
<td width="33%" valign="top">

### Reglas claras
La persona define **qué** puede hacer el agente y **con cuánto**.

- Colchón, topes por operación y por día, % de impuestos, presupuesto mensual y vencimiento de solicitudes.
- Las aplica **código determinista** (`motor/`): la IA no se las puede saltar.
- Si la IA propone cambiar una regla, queda **pendiente** hasta que pulses *Confirmar*; vence en 10 min.

</td>
<td width="33%" valign="top">

### Control humano
Lo importante **lo apruebas tú**.

- El agente solo **prepara** pagos y conversiones.
- Botones *Aprobar / Rechazar* en Telegram y en la **Bandeja** web, con vencimiento.
- Al aprobar: *preview → confirm → estado*, sin ejecutar nunca dos veces.
- Aceptar términos legales **jamás** se automatiza.

</td>
<td width="33%" valign="top">

### Transparencia
Te explica **qué hizo, por qué y con cuánta plata**.

- Separa lo **observado** (Belo), lo **confirmado** por ti y lo **estimado**.
- **La IA no puede inventar números:** el código verifica cada cifra.
- **Bitácora** de todo lo que pasó.
- Lo simulado siempre dice **"Datos simulados"**.

</td>
</tr>
</table>

### Nadie mueve plata sin ti

```mermaid
sequenceDiagram
    autonumber
    actor P as Tú
    participant T as Telegram
    participant A as Agente IA
    participant M as Motor de reglas
    participant B as Belo (MCP)

    P->>T: "Págale 300 USDT a Ana"
    T->>A: mensaje
    A->>M: preparar_pago(Ana, 300 USDT)
    M->>B: contactos y redes (solo lectura)
    M-->>M: ¿Ana es conocida? ¿cabe en topes, colchón y presupuesto?
    M-->>T: Pago listo · por qué · cuánto · comisión
    T-->>P: [ Aprobar ] [ Rechazar ]
    P->>T: Aprobar
    T->>B: preview → confirm (solo si la escritura está habilitada)
    B-->>T: estado de la operación
    T-->>P: "Listo: enviaste 300 USDT a Ana por la red más barata"
```

---

## La IA, con intención

| La IA **sí** | La IA **no** |
|---|---|
| Entiende lo que escribes, con tus palabras | Hace cuentas: eso lo hace el motor, en `Decimal` |
| Elige entre **herramientas propias** (consultar, simular, registrar, preparar) | Recibe herramientas `belo_*` directas |
| Redacta la explicación en lenguaje simple | Pone números que no salieron de una herramienta |
| Propone cambios de reglas | Los aplica sin tu *Confirmar* |

- Proveedor intercambiable: **Gemini, Groq, DeepSeek o Anthropic**, o ninguno (el bot sigue con comandos).
- Tus datos reales solo llegan a la IA si lo autorizas (`LLM_DATOS_REALES=true`).
- **Auditor Rojo** (`tests/auditor_rojo/`): ataques automáticos en los tests (dirección cambiada, *"ignora tus
  reglas"*, cotización vencida, doble confirmación).

---

## Cómo usa el MCP de Belo

Se conecta a `https://b2b.belo.app/mcp` con **OAuth de solo lectura** (`/conectar` en Telegram) y registra
su cliente automáticamente (DCR).

| Para qué | Herramientas de Belo |
|---|---|
| Saldos, gastos y conciliación de cobros | `belo_get_balances`, `belo_list_transactions` |
| Plata quieta que podría rendir | `belo_list_vaults` |
| Antifraude y red más barata | `belo_list_contacts`, `belo_get_transfer_networks` |
| Cobrarle a un cliente (`/cobrar`) | `belo_get_deposit_addresses` |
| Ejecutar lo aprobado (**apagado por defecto**) | `belo_preview_*`, `belo_confirm_*`, `belo_get_transaction` |

---

## Arquitectura

```mermaid
flowchart LR
    subgraph Canales
        TG["Telegram<br/>día a día"]
        WEB["Web Streamlit<br/>15 pantallas"]
    end
    subgraph Cerebro
        AG["Agente IA<br/>entiende y redacta"]
        HE["Herramientas propias"]
        MO["Motor determinista<br/>reglas · saldo seguro · rutas"]
        BA["Bandeja de aprobación"]
    end
    subgraph Datos
        FA{{"banco/fabrica.py"}}
        SIM["Belo simulado"]
        MCP["Belo MCP<br/>OAuth"]
        DB[("SQLite / Postgres<br/>bitácora")]
    end

    TG --> AG --> HE --> MO
    WEB --> MO
    MO --> BA
    MO --> FA
    FA --> SIM
    FA --> MCP
    MO --> DB
```

**Puertos y adaptadores:** el motor no sabe si habla con Belo real o simulado. Conectar la cuenta real es
cambiar `BANCO_MODO=mcp`. Detalle por capa en `docs/arquitectura.md`.

---

## Pruébalo en vivo

Smart Lukas está desplegado en Google Cloud. Se usa desde Telegram para el día a día y desde el panel web para
verlo y configurarlo todo.

### 1. Encuentra el bot en Telegram

| | |
|---|---|
| **Nombre** | Smart Lukas |
| **Usuario** | [`@smartlukas_bot`](https://t.me/smartlukas_bot) |
| **Enlace directo** | https://t.me/smartlukas_bot |

Abre el enlace desde el celular o el computador, o busca `smartlukas_bot` en la barra de búsqueda de Telegram,
y toca **Iniciar**. No hace falta crear cuenta ni contraseña: Telegram identifica a cada persona y cada quien ve
solo sus datos.

### 2. Conecta tu cuenta de Belo (una sola vez)

1. Escribe `/conectar` y toca el botón **Conectar mi Belo**.
2. Inicia sesión en Belo con tu usuario y autoriza el acceso de **solo lectura**. Smart Lukas nunca ve tu contraseña.
3. Al terminar se abre una página que no carga (su dirección empieza por `127.0.0.1`). Es normal.
4. Copia esa dirección y pégala en el chat del bot:
   - En el navegador de Telegram: menú **⋮** → **Copiar enlace**.
   - En Chrome o Safari: toca la barra de direcciones → **Copiar**.
5. El bot responde *"Listo, tu cuenta de Belo quedó conectada"*.

Este paso manual existe porque Belo solo devuelve automáticamente a dominios de su lista permitida; cuando
habiliten el del servidor, la conexión será de un solo toque. Desde un computador también se puede usar
`python scripts/conectar_local.py https://smart-lukas-api-4bsixkaeva-uc.a.run.app`, que completa el paso 3 y 4 solo.

### 3. Úsalo

Escríbele en lenguaje natural:

- *"¿Cuánto tengo libre este mes?"*
- *"Acme me debe 800 dólares para el 15 de diciembre."*
- *"¿Me alcanza si el cliente me paga dos semanas tarde?"*
- *"Mi presupuesto mensual es 2000 dólares."* (pide confirmación con un botón)
- *"Págale 100 USDT a María."* (lo valida y lo prepara; el pago se aprueba en Belo)

O usa el menú de botones y los comandos:

| Comando | Qué hace |
|---|---|
| `/saldo` | Saldos de tu cuenta de Belo |
| `/libre` | Cuánto puedes gastar sin tocar compromisos, colchón ni impuestos |
| `/cobros` | Cobros esperados y su estado |
| `/metas` · `/reglas` | Metas de ahorro y reglas vigentes |
| `/cobrar <activo>` | Tu dirección de Belo para que un cliente te pague |
| `/reporte <mes> excel\|word` | Reporte del mes como archivo |
| `/avisos on\|off` | Activa o apaga los avisos diarios |
| `/web` | Enlace personal para abrir el panel web |

### 4. Pide reportes

- `/reporte 2026-11 excel`: Excel con cinco hojas (Resumen, Ingresos por cliente, Gastos, Comisiones y Metas).
- `/reporte 2026-11 word`: resumen narrativo del mes, listo para compartir con tu contador.
- También se descargan desde el panel web, en *Reglas y ajustes → Reportes y ajustes*.

### 5. Abre el panel web

Escribe `/web` en el bot: recibes un enlace personal, de un solo uso y válido por 10 minutos, que abre el panel con
**tus** datos. La sesión dura 12 horas. Desde ahí ves el panorama completo con gráficas, editas cobros, compromisos,
metas y reglas, apruebas operaciones en la bandeja y descargas reportes; todo lo que cambies lo ve el bot, y al revés.

- **Panel web:** https://smart-lukas-web-4bsixkaeva-uc.a.run.app
- Sin el enlace de `/web`, el panel pide una clave de acceso de demostración (solicítala al equipo).

---

## Pruébalo en 1 minuto (sin credenciales)

```bash
cp .env.example .env                       # vacío = todo simulado
pip install -r requirements.txt
streamlit run app.py                       # la web, con reloj de simulación
python scripts/demo.py                     # el caso Laura en consola
python scripts/probar_sin_credenciales.py  # Telegram → agente → motor → banco → bandeja, sin red
pytest -q                                  # más de 580 tests, sin red
```

<details>
<summary><b>Conectarlo con Belo y Telegram reales</b></summary>

1. Llena `.env`: token de `@BotFather`, `CIFRADO_LLAVE` (Fernet), `BANCO_MODO=mcp` y, si quieres, la llave
   de IA. **Nunca se escriben secretos en el repo.**
2. Valida y arranca:

   ```bash
   python scripts/arrancar.py --validar   # revisa el .env sin imprimir secretos
   python scripts/arrancar.py             # FastAPI + bot + OAuth + tareas programadas
   ```

3. En Telegram: `/start` → `/conectar` → autoriza **solo lectura** en Belo → `/saldo`.

Guía completa: `docs/como-conectar.md` · Desarrollo local paso a paso: `docs/desarrollo-local.md` ·
Despliegue en Google Cloud (Cloud Run + Cloud SQL + Scheduler): `docs/despliegue.md`.

</details>

<details>
<summary><b>Qué es real y qué es simulado</b></summary>

| Pieza | Estado |
|---|---|
| Motor, reglas, saldo seguro, presupuesto, agente, bandeja, bitácora, reportes | Real (código y tests) |
| Banco | **Simulado** por defecto (`fuente="simulado"`). Adaptador MCP con OAuth de solo lectura implementado y probado con fakes. |
| Escrituras en Belo | Implementadas y probadas con fakes; **apagadas** por defecto (`BELO_ESCRITURA_HABILITADA=false`). |
| Telegram | Real con token (polling en local, webhook en la nube). |
| Web | Acceso con link de un solo uso desde `/web` o con la clave `WEB_CLAVE`. |
| IA | `ninguno` por defecto; con llave en `.env` entiende, elige herramientas y redacta. |
| Datos de la demo | Caso Laura, rotulados como **"Datos simulados"**. |

**Pendientes conocidos**

- **Retorno automático de OAuth:** Belo solo acepta URLs de retorno de su lista permitida. Mientras agregan el
  dominio del servidor, `/conectar` usa el modo manual (la persona pega en el bot la dirección de retorno, o usa
  `scripts/conectar_local.py` desde un computador).
- **Pagos reales:** requieren que Belo habilite los permisos de escritura (`transfers:initiate`, `swaps:execute`) y un
  sandbox para probarlos. Hasta entonces Smart Lukas prepara y valida, y el pago se hace en Belo.
- **IA con datos reales:** con un plan gratuito, el proveedor de IA puede usar los datos para entrenar. Para usuarios
  reales se debe usar un plan que no lo haga (`LLM_DATOS_REALES` documenta esa decisión).

</details>

<details>
<summary><b>Mapa del repo</b></summary>

```
core/       contrato: modelos y puertos
banco/      adaptadores: MCP de Belo, Belo simulado, mercado, reloj y datos de ejemplo
almacen/    persistencia (SQLite / Postgres) con tokens cifrados
motor/      reglas y cálculos: saldo seguro, cobros, metas, presupuesto, rutas, redes,
            antifraude, avisos, reportes, bandeja de aprobaciones y ejecutor
agente/     IA: cliente LLM intercambiable, herramientas propias y verificación de cifras
canales/    Telegram: bot y envío de mensajes
servidor/   FastAPI: webhook, OAuth de Belo y tareas programadas
web/        panel en Streamlit (pantallas, graficas/, analisis/) · entrada: app.py
scripts/    arranque local, demo, prueba sin credenciales y conector de OAuth
tests/      pruebas sin red y pruebas de seguridad adversarias (auditor_rojo/)
docs/       arquitectura, conexión, desarrollo local y despliegue
```

Las dependencias van en un solo sentido: `core` → `banco`/`almacen` → `motor` → `agente` → `canales` → `servidor`.

Cada carpeta tiene su `README.md`; el flujo de un mensaje de Telegram hasta Belo está en `docs/arquitectura.md`.

</details>

---

## Por qué Belo podría llevarlo a producto

| | |
|---|---|
| **Enchufable** | Puertos y adaptadores: de simulado a Belo real cambiando una variable. |
| **Desplegable** | Docker y Google Cloud (Cloud Run, Cloud SQL Postgres, Scheduler para avisos y conciliación diaria). |
| **Seguro por diseño** | Tokens cifrados, dinero en `Decimal`, escritura apagada por defecto y aprobación humana antes de cada operación. |
| **Probado** | Más de 580 tests sin red (MCP, IA y Telegram falsos) y documentación en cada carpeta. |

<details>
<summary><b>Cómo trabajamos</b></summary>

- Ramas por funcionalidad e integración a `develop` con la suite en verde; `main` recibe versiones estables.
- Commits pequeños y descriptivos; sin secretos en el repositorio (todo sale de variables de entorno).
- Cambios al contrato compartido (`core/`): solo se agregan campos, y se registran en `docs/cambios-contrato.md`.

</details>

<div align="center">

**Hecho para el Hackathon 30X · Reto "Banca agéntica" de Belo**

</div>
