# Smart Lukas · el copiloto de caja del freelancer

> Hacemos que te paguen, te decimos cuánto puedes gastar sin quedarte corto, cuidamos a quién le pagas y por
> dónde, y te lo dejamos en un reporte. Telegram para el día a día, web para el panorama, y **ningún peso se mueve
> sin tu aprobación en Belo**.

Proyecto del reto de **Belo** (banca agéntica). Propuesta completa en `PLAN.md`; mapa técnico en `docs/arquitectura.md`.

## 1. Qué hace

| Módulo | Para qué sirve |
|---|---|
| Cobrador | Registra cobros esperados, facturas y recordatorios. Un cobro esperado nunca cuenta como dinero disponible. |
| Saldo seguro | Cuánto puedes gastar hoy sin quedarte corto (impuestos, colchón y compromisos aparte). |
| Metas y reglas por chat | "Ahorra 200 USD al mes" o "no más de 300 por operación" se vuelven reglas editables. |
| Pagar seguro y barato | Verifica destinatario, compara redes y costos, y pide aprobación. |
| Reportes y avisos | Reportes (Excel/Word) y avisos programados por Telegram. |

**Principio central:** las reglas y las cuentas son código determinista; la IA solo entiende, elige herramientas
propias y redacta. El agente nunca recibe herramientas `belo_*` directas.

## 2. Cómo correrlo (sin credenciales)

```bash
source .venv/Scripts/activate        # Windows (Git Bash)
cp .env.example .env                 # vacío = BANCO_MODO=simulado, LLM_PROVEEDOR=ninguno
streamlit run app.py                 # web con las 8 pantallas
python scripts/demo.py               # recorre el caso de Laura (USDC/USDT/COLt simulados)
pytest -q                            # suite completa, sin red
```

- Arranque integrado (FastAPI, Telegram polling, OAuth y tareas): `python scripts/arrancar.py`; despliegue en `docs/despliegue.md` y guía GCP en `docs/despliegue-gcp.md`.
- Bot con menú de botones: modo polling (`TELEGRAM_MODO=polling`), ver `canales/README.md`.
- Variables de entorno: `.env.example`. Nunca se escriben secretos en el repo.

## 3. Real vs simulado

| Pieza | Estado |
|---|---|
| Motor, reglas, saldo seguro, agente, bandeja, almacén, web, reportes | Real (código y tests) |
| Banco | **Simulado** por defecto (`fuente="simulado"`); el adaptador MCP y OAuth de solo lectura están implementados y probados con fakes, pero la cuenta real aún no se conectó |
| LLM | `ninguno` por defecto; con llave en `.env` redacta y elige herramientas |
| Telegram | Respuestas simuladas etiquetadas; botones solo registran una decisión local, no aprueban pagos en Belo |
| Web | Una identidad local compartida persiste reglas y gastos fijos; sin autenticación, solo para uso privado. MCP se bloquea. No desplegar para varias personas ni conectar cuentas reales desde la web. |
| Datos de demo | Caso Laura, etiquetados como simulados |

Lo pendiente de parte humana (token, llave LLM, OAuth, prueba real de Belo) está en `PENDIENTES.md`.

## 4. Seguridad

- Ninguna escritura contra Belo se prueba en real: todo flujo de escritura corre con `BANCO_MODO=simulado` o fakes.
- Toda operación pasa por el motor: reglas, colchón y verificación de destinatario; lo grande va a la bandeja.
- `belo_accept_pix_payout_terms` nunca se automatiza (acto legal de la persona).
- Tras un timeout de confirmación se consulta el estado antes de reintentar.
- Distinción siempre explícita: **observado** (dato de Belo), **confirmado por la persona**, **estimado**.
- Dinero siempre en `Decimal`. El Auditor Rojo (`auditor_rojo/`) ataca al agente en los tests
  (dirección cambiada, ignorar reglas, cotización vencida, doble confirmación).
- Secretos solo por variables de entorno.

## 5. Mapa del repo

| Carpeta | Responsabilidad |
|---|---|
| `core/` | Contrato compartido: modelos y puertos |
| `banco/` | Adaptadores (simulado, MCP de Belo, mercado) y `fabrica.py` |
| `motor/` | Reglas, saldo seguro, cobrador, metas, redes, reportes |
| `agente/` | Agente LLM con herramientas propias |
| `canales/`, `servidor/` | Bot de Telegram, FastAPI, OAuth y avisos |
| `aprobaciones/`, `almacen/` | Bandeja de aprobaciones y persistencia |
| `ui/`, `viz/`, `analisis/`, `app.py` | Web Streamlit |
| `auditor_rojo/` | Ataques automáticos de seguridad |
| `fakes/`, `fixtures/`, `scripts/`, `tests/`, `docs/` | Apoyo, datos, utilidades, pruebas y documentación |

Cada carpeta tiene su `README.md`; el diagrama y el flujo de un mensaje de Telegram a Belo están en `docs/arquitectura.md`.

## 6. Cómo trabajamos

- Rama `feat/copiloto`; commits pequeños, uno por tarea, con la suite en verde; nada se sube sin que la persona lo haga.
- Reglas para agentes en `CLAUDE.md`; avance en `PROGRESO.md`; bloqueos en `PENDIENTES.md`.
- Loop autónomo: `docs/loop-agente.md`. Cambios al contrato: `docs/cambios-contrato.md`.
