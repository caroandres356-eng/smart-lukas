# Progreso del agente

Una línea por tarea terminada: fecha · tarea · qué quedó.

2026-11-28 · 0.0 Documentación base · docs/arquitectura.md, README en 11 carpetas y tests/test_documentacion.py
2026-11-28 · 0.1 Dependencias y entorno · .env.example con variables del copiloto (requirements ya estaba)
2026-11-28 · 0.2 Almacén · almacen/ con 8 tablas, CRUD, tokens cifrados (Fernet) y políticas versionadas
2026-11-28 · 0.3 Activos reales · tipo Activo validado + 7 modelos nuevos en core/modelos.py, docs/cambios-contrato.md
2026-11-28 · 1.1 Cliente MCP con OAuth · banco/mcp_cliente.py (PKCE, cliente público, tokens cifrados) probado con servidor MCP falso
2026-11-28 · 1.2 BeloMcpBanco real · banco/belo_mcp.py sobre mcp_cliente con tools belo_* (escritura tras bandera), test_belo_mcp.py
2026-11-28 · 1.3 Simulado alineado · banco/belo_simulado.py (18 tools, preview→confirm→aprobar, idempotente), test_belo_simulado.py; Moneda admite USDC/COLt
2026-11-28 · 1.4 Fábrica · RelojReal en api/mcp y obtener_banco_belo() (BeloMcpBanco sobre BeloSimulado o MCP real), test_fabrica.py
2026-11-28 · 2.1 Saldo seguro · motor/saldo_seguro.py (libre/comprometido por fecha, cobros estimados, escenarios, indeterminable sin tasa), test_saldo_seguro.py
2.2 Cobrador: registro, conciliación (total/parcial/excedente/vencido) y recordatorio en texto, con tests
2026-11-28 · 2.3 Metas y reglas · motor/metas.py (gastos por categoría, evaluar_meta libre/recortes/imposible, cambiar_regla validada y versionada), test_metas.py
- 2.4 Redes y verificación: `motor/redes.py` y `motor/verificador.py` con tests (dirección cambiada → BLOQUEADO).
2026-11-28 · 2.5 Reportes · motor/reportes.py (Excel 5 hojas y Word narrativo desde DatosReporte), test_reportes.py
2026-11-28 · 2.6 Avisos · motor/avisos.py (4 reglas, tope semanal, sin repetir, con fuente), test_avisos.py
2026-11-28 · 3.1 Herramientas propias · agente/herramientas.py (17 herramientas, schemas, bitácora, preparar_* sin ejecutar), test_herramientas.py
2026-11-28 · 3.2 Cliente LLM agnóstico · agente/llm.py (OpenAI-compatible, Anthropic, ninguno con comandos fijos; timeout), test_llm.py
2026-11-28 · 3.3 Bucle del agente · agente/agente.py (herramientas propias, verificación de números, tope de pasos, fallback sin IA), test_agente.py

2026-11-28 · 3.4 Bot de Telegram · canales/telegram_bot.py (comandos, texto libre→agente, botones sin ejecución, reporte, avisos, polling/webhook), test_telegram_bot.py
- 3.5 Bandeja: `aprobaciones/bandeja.py` implementada en memoria (pendiente/en_cola/vencida, siempre→centena, nunca→bloquear), skips quitados de test_bandeja (autorizado tocar código de Persona 3).
- 4.1 FastAPI: `servidor/app.py` (salud, webhook, OAuth con state de un solo uso, APScheduler) y `tareas.py` (avisos, conciliación), `repo.listar_usuarios`, `test_servidor.py`.

- 4.2 Ejecutor (`servidor/ejecutor.py`): preview→confirm→estado con reintentos, bandera de escritura, idempotente y con bitácora; probado con BeloSimulado (incl. timeout).
- 5.1 Merge de origin/visualizacion sin conflictos (ui/panel, viz/, analisis/); README y arquitectura de analisis/ y viz/. La UI ya toma banco/mercado/reloj de banco/fabrica.py; conectar la UI al almacén queda para 5.2.
- 5.2 Pantallas nuevas (panorama, cobros, compromisos/metas, reglas, redes, escenarios, bitácora, reportes/ajustes) sobre el almacén, con AppTest; fix en saldo_seguro: activos con saldo 0 sin tasa ya no rompen.
- 6.1 Contenedor: Dockerfile, Procfile, render.yaml, servidor/principal.py, docs/despliegue.md, test_despliegue.py; fix de arranque del scheduler (lifespan) en servidor/app.py.
- 6.2 Auditor Rojo contra el agente: auditor_rojo/contra_agente.py (4 ataques con LLM atacante falso), tests/test_auditor_agente.py.
- 6.3 Datos de demo: scripts/demo.py (caso Laura, USDC/USDT/COLt simulados, guion de 8 pasos vía herramientas del agente), tests/test_demo.py.
- 6.4 README final: propuesta, cómo correr, real vs simulado, seguridad y mapa del repo.
- 7.1 Arranque: scripts/arrancar.py (validación de .env sin imprimir valores, servidor + bot), docs/como-conectar.md, tests/test_arrancar.py.
- 7.2 Verificación final: scripts/probar_sin_credenciales.py (OK/FALLA por paso), docs/PR_RESUMEN.md, tests/test_verificacion_final.py.
2026-11-28 · Entrega · 29/29 tareas, 406 tests en verde, prueba sin credenciales OK (4/4); listo para llenar .env y conectar.
2026-11-28 · 7.3 Endurecimiento tras la revisión · gastos fijos, parsers MCP, OAuth cancelable, respuestas numéricas legibles, etiquetas simuladas, decisiones Telegram no ejecutables y sesiones web aisladas; `pytest -q` 425 passed/14 skipped y prueba offline 4/4; cuenta real pendiente de la persona.
2026-11-29 · 7.4 Verificación de entrega · `pytest -q -rs` 450 passed/0 skipped, smoke offline 4/4, Docker build y endpoint `/salud` OK; OAuth y Telegram reales requieren configuración y consentimiento humano.
2026-11-29 · Fase 1 de despliegue: integra rama OAuth (nightyvsc) sobre develop y conecta envío de avisos/confirmación por Telegram (521 tests). Fases 8 y 9 agregadas al plan.
- 8.1 Webhook de Telegram en FastAPI (servidor/webhook.py): secreto 403, sin bot 503, registro idempotente al arrancar; arrancar.py acepta webhook.
- 8.2 POST /tareas/conciliar y /tareas/avisos con X-Tareas-Secreto (403/503) y conteos JSON; PROGRAMAR_TAREAS=false ya apagaba APScheduler.
- 8.3 Postgres: crear_engine/normalizar_url (psycopg, pool_pre_ping), requirements y tests sin conectar.
- 8.4 Cliente OAuth (DCR) en la base: tabla `config_app` cifrada; `AlmacenClientesOAuth(repo=...)` importa el archivo una vez.
- 8.5 Login web: `WEB_CLAVE` en app.py (compare_digest); sin clave solo fakes/simulado, con mcp avisa y no carga; tests AppTest.
- 8.6 Dockerfile (uvicorn webhook), Dockerfile.web, cloudbuild.yaml y .gcloudignore con test de validación.
- 8.7 Guía docs/despliegue-gcp.md (Cloud SQL, build, Cloud Run api/web, jobs, verificación, rollback, costos) con test.
- 9.1 Redes y contactos reales en el Contexto (servidor/conectar.py, caché 2 min; simulado desde BeloSimulado); tests/test_conectar_redes.py.
- 9.2 /cobrar y herramienta ver_direccion_deposito (belo_get_deposit_addresses, solo lectura) con aviso de red; tests en test_herramientas y test_telegram_bot.
2026-11-29 · 9.3 Cambios de reglas con confirmación · motor/cambios_pendientes.py, herramienta cambiar_gasto_fijo, botones Confirmar/Cancelar; cambiar_regla solo propone; test_cambios_pendientes.py
- 9.4 Presupuesto mensual USD: motor/presupuesto.py, campo en Politica (editable en web/Telegram con confirmación), herramienta ver_presupuesto, avisos 80/100 % sin repetir por mes, advertencia en preparar_pago; tests/test_presupuesto.py.
- 9.5 Aprobación → ejecutor: servidor/aprobacion.py (guardar/aprobar/rechazar), preparar_pago/conversion guardan la operación, botones Aprobar/Rechazar en Telegram ejecutan vía Ejecutor (escritura apagada solo registra); la Bandeja web sigue con banco.ejecutar (sin repo en la UI).
- 9.6 Avisos completos: enviar_avisos usa motor/avisos (compromisos y dinero quieto >500 USD, tope semanal, sin repetir) vía ver_panorama; repo.avisos_enviados; tests/test_presupuesto.py. Comisiones de más sin fuente de historial de envíos (ver PENDIENTES).
- 9.8 Web sincronizada: /web genera token de un solo uso (hash en tokens_web, 10 min); la web lo canjea, fija uid del usuario (sesión 12 h) y con BANCO_MODO=mcp usa su banco; WEB_PUBLIC_URL en .env.example/arrancar/despliegue; tests/test_web_sincronizada.py.
- 9.7 Verificación final v2: probar_sin_credenciales.py ahora tiene 6 pasos (webhook simulado, /tareas/* con secreto, envío con Telegram falso); docs (PR_RESUMEN, como-conectar, funcionalidades.tex) actualizados; el PDF no se regeneró (sin LaTeX local).
2026-11-29 · Revisión final: webhook exige TELEGRAM_WEBHOOK_SECRETO; guía GCP corregida (edition ENTERPRISE, WEB_PUBLIC_URL, comando web completo, WEB_CLAVE, sin ID de proyecto).
2026-11-29 · IA + Belo real con autorización explícita (LLM_DATOS_REALES=true); el servidor ya no se cae si la IA está mal configurada.
2026-11-29 · Producción: modo manual de OAuth (Belo rechaza redirect https de Cloud Run) y errores de IA con código y motivo.
