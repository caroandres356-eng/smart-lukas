# Estado del producto, competencia y diferenciacion

Fecha de corte: 2026-11-28. Repositorio revisado en `develop`; `origin/visualizacion` se considera trabajo entrante, no integrado. La conexion a Belo se reviso de forma estatica; no se invocaron tools ni se leyeron datos de cuenta.

## Conclusiones ejecutivas

1. **La idea inicial no es diferenciadora hoy.** Comparar conversiones por tipo de cambio, apartar impuestos, guardar un colchon, cubrir gastos de freelancers, aplicar reglas deterministicamente, pedir aprobacion humana y explicar el resultado ya aparece en proyectos publicos del reto.
2. **CFO Agentico es el solapamiento directo mas fuerte.** Su especificacion incluye freelancers/migrantes, plan ante un ingreso, perfilado de gastos, impuestos, colchon, cambio para obligaciones, tolerancia FX, escalera de autonomia y doble aprobacion Belo.
3. **La ventaja que si podemos construir** es cambiar de “otro agente que decide como mover dinero” a **un comprobante de liquidez segura para ingresos variables**: cuanto se puede gastar antes del siguiente pago, que obligaciones quedan cubiertas y que cambia si un pago se atrasa o la cotizacion empeora.
4. **No hacer ejecucion autonoma en el MVP.** Empezar de solo lectura y con compromisos confirmados por la persona. Las previsiones se distinguen de saldos/cotizaciones firmes; Belo conserva su aprobacion para cualquier operacion.
5. El repositorio actual todavia no implementa ese diferenciador ni integra el MCP real. Es un prototipo local con motor de simulacion, interfaz parcial y conectores mock.

## Inventario del repo actual

| Area | Estado comprobable en `develop` | Pendiente / riesgo |
|---|---|---|
| Contrato de dominio | Modelos Pydantic, `Decimal`, fechas UTC, politicas y propuestas en `core/modelos.py`. | Monedas fijas `USD/COP/USDT`, una cotizacion generica y `Operacion` sin destinatario, quote ID ni estado de aprobacion. No representa los activos/rieles reales de Belo. |
| Banco y mercado simulados | `BancoSimulado`, SQLite, reloj de prueba, TRM Socrata/cache y fixtures. | Rendimiento y spreads del demo son sinteticos. Una TRM historica de datos.gov.co no es cotizacion ejecutable de Belo. |
| Motor determinista | `motor/politica.py`, `rutas.py`, `decisor.py`, `explicador.py` y `backtest.py` implementados. Los tests del motor no estan marcados como skip. | La estrategia central de 3 rutas y “ganar mas COP” se solapa con otros proyectos. El UI todavia llama ahorro a resultados simulados/proyectados. |
| Bandeja | Contrato/clase y expectativas escritas en `aprobaciones/bandeja.py`. | Todos sus metodos lanzan `NotImplementedError`; 9 tests en `tests/test_bandeja.py` estan omitidos. |
| UI en `develop` | Streamlit con las 6 rutas/pantallas: pago, rutas, operaciones, bandeja, politica y cierre. | Es una UI de prototipo con datos de ejemplo; varias vistas muestran `pendiente diseño final`. La bandeja depende del backend faltante. |
| Rama entrante `origin/visualizacion` | 26 archivos, cerca de 2.5k lineas: rediseño, panel, calendario, graficas y analisis de escenarios/punto de equilibrio, mas guia de despliegue. | No esta integrada en `develop`; aporta visualizacion, no reemplaza `aprobaciones.Bandeja` ni convierte el adaptador MCP en compatible. Aporta mejora visual, no diferenciacion defendible por si sola. |
| Adaptadores Belo | `belo_api.py` y `belo_mcp.py` tienen parsers y pruebas con mocks. | `belo_mcp.py` presupone `get_balances`, `get_quote`, `get_yields`, `execute_transaction`, `list_transactions`, y hace HTTP JSON-RPC sin OAuth ni sesion. No corresponde al catalogo MCP actual. |
| Mandatos AP2 | HMAC local, expiracion y comparacion de campos con tests. | No esta conectado al flujo de Belo. Un HMAC local no reemplaza la aprobacion de Belo. Usa secreto efimero en desarrollo cuando no se configura una clave. |
| Auditor Rojo | Generacion de escenarios, contratos, reporte y pruebas. Verifica validacion de payload e idempotencia con fakes. | Escenarios que requieren LLM/MCP se reportan como esqueleto; aun no prueban ataques contra el agente real conectado. |
| Documentacion y checklist | README explica el prototipo y caso Laura. | El checklist de Persona 2 estaba obsoleto; el plan de “llegada” de acceso MCP tambien. El caso Laura usa supuestos ficticios de `USD/COP`, 10% de rendimiento y “ahorro”. |
| Pruebas | Hay tests para dominio, motor, adaptadores con mocks, simulador y auditor. | Suite completa no validada en este entorno en la revision previa porque `pytest` no estaba instalado. Contrato real de Belo y bandeja estan excluidos/omitidos. |

### Trabajo entrante

`origin/visualizacion` ya contiene dashboard, calendario, componentes comunes y visualizaciones de rutas/flujo, evolucion y escenarios de variacion del dolar/punto de equilibrio. Asumir que se integrara ayuda a planificar, pero no marcarlo como “hecho en develop” hasta integrar y probar. Esa rama no implementa `aprobaciones/bandeja.py`; los tests pendientes de bandeja siguen siendo un bloqueo para el recorrido completo.

## MCP real: encaje y limites para el producto

La conexion visible del usuario ofrece 18 tools `belo_*`; el inventario de nombres y funciones, junto con los `inputSchema` JSON Schema del snapshot estatico, estan en [belo-mcp-research.md](belo-mcp-research.md) y [belo-mcp-input-schemas.json](belo-mcp-input-schemas.json). Sus grupos funcionales son:

- 11 tools de lectura: balances, activity/transacciones, contactos, depositos, redes de transferencia, bovedas, precio Pix y titular Pix.
- 3 tools de cotizacion/preparacion: swap, transfer y Pix payout. Aunque se llamen preview, requieren scopes de operacion y pueden crear una cotizacion con vencimiento; no tratarlas como lectura inocua.
- 1 aceptacion de terminos Pix: accion legal que requiere consentimiento concreto.
- 3 confirmaciones: swap, transferencia y Pix. Inician operaciones que requieren autorizacion del cliente en Belo y verificacion posterior del estado.

Implicaciones para alcance:

- No hay base para decir que `account.yields` sea una tool separada: la referencia MCP reporta rendimiento dentro de balances/bovedas.
- Las bovedas se consultan, pero el catalogo documentado no ofrece depositar/retirar de ellas.
- No prometer transferencias, pagos recurrentes o retiro local para una geografia hasta comprobar el rail, moneda y permiso exactos. El nombre `COP` en el simulador no significa que exista ese saldo/rail en Belo.
- El servidor MCP es la frontera de ejecucion, no una capacidad para saltarse aprobaciones. Flujo financiero: `preview -> confirm -> aprobacion Belo -> consultar estado`.
- No se ha enumerado `resources/list`, `resources/templates/list` ni `prompts/list`; no afirmar que existen o no existen.

## Competencia publica revisada

Snapshot de repos publicos de GitHub al 2026-11-28. La evaluacion se basa en los README/specs publicados, no en auditoria de codigo completa ni en disponibilidad comercial. “Mismo reto” no equivale a mismo equipo o empresa.

| Proyecto | Solapamiento relevante | Diferencia frente a Smart Lukas |
|---|---|---|
| [CFO Agentico](https://github.com/ingrevelo/cfo-agentico) | **Muy alto.** Para freelancers/migrantes con ingresos y gastos en monedas distintas: perfilado, obligaciones, reservas de impuestos y colchon, planes al llegar ingresos, FX, autonomia por categoria, aprobacion humana y log MCP. Tambien lista las 18 tools de Belo en un snapshot documentado como verificado con `tools/list`. | Smart Lukas hoy tiene motor de 3 rutas, UI Streamlit y un backtest local; eso no basta para distinguirlo. El README consultado llama al proyecto especificacion/estructura en construccion, mientras su doc de estado reporta integracion MCP y varias piezas en curso. |
| [Candado](https://github.com/davidblas5000/candado-banca-agentica) | **Alto en confianza/seguridad.** Motor de reglas, reservas, destinatarios, recibos, aprobaciones puntuales, tolerancia FX, proteccion frente a prompt injection y auditoria. | Centrado en un gate que delimita herramientas del LLM; no en un comprobante de liquidez personal previo al siguiente ingreso. Su README declara MCP real pendiente. |
| [Belopets](https://github.com/Islas-Kryga/belopets) | Taxie reserva impuestos/emergencias para freelancers; Piggie ahorro/rendimiento; Spike presupuesto y suscripciones; cada agente acotado por reglas, explicacion y aprobacion. | En el README revisado, la idea/demo es simulada y el proyecto esta en construccion. Aun asi, demuestra que “subagentes especializados + reglas/aprobacion” tampoco diferencia. |
| [Belo Llavero](https://github.com/NicoRLasso/30x_belo_llavero) | Presupuesto compartido, limites, QR/Telegram y aprobacion del dueño para otra persona. | Resuelve acceso delegado de confianza/familia, no plan de caja del freelancer. |
| [Llega](https://github.com/giovanny4561/llega) | Remesas transfronterizas, controles antiestafa, precio total, pago retenido y reclamacion/reembolso si no se recoge. | Resuelve envio remitente-destinatario y fraude de remesas, no liquidez recurrente de freelance. |
| [Mandato (Blinka)](https://github.com/giovanny4561/mandato-blinka) | Del mismo autor que presenta Llega como trabajo anterior: CxP, lectura de facturas/documentos y decision de pagar/escalar/bloquear bajo mandato. | Inspiracion para convertir evidencia documental en reglas verificables; su caso es cuentas por pagar empresariales, no manejo de liquidez individual. |

La conclusion de competencia es directa: “agente que mira saldo, aparta impuestos, maximiza conversion, aprende reglas y pide aprobacion” ya esta ocupado como espacio conceptual. No presentar Smart Lukas como unico o primero en eso.

## Propuesta de producto: Smart Lukas “Saldo seguro”

### Para quien

Freelancer independiente con ingresos variables y obligaciones en fechas concretas, que no puede responder con confianza: “cuanto de este saldo ya esta comprometido y cuanto puedo gastar antes de mi proximo pago?”.

### Resultado que promete (limitado y comprobable)

**Un comprobante de saldo seguro** que muestra, para un horizonte que el usuario elige:

- dinero observado y fecha de ultima consulta;
- obligaciones que el usuario confirmo, con fecha y moneda;
- pagos de clientes esperados, claramente marcados como estimados (nunca como saldo);
- cuanto queda sin asignar despues de obligaciones y colchon;
- fechas y escenarios donde aparece un deficit si un pago se atrasa o el cambio se mueve dentro de un rango declarado;
- fuente, supuestos, algebra y datos que harian cambiar el resultado.

El producto garantiza el calculo y la aplicacion de reglas sobre los datos y escenarios declarados; **no garantiza que un cliente pague, que una cotizacion futura se cumpla, que los impuestos esten bien calculados ni que un banco procese a tiempo**. Si faltan datos criticos, muestra “no se puede determinar” en lugar de una falsa seguridad.

### Lo diferente

- Cambia el objetivo de “obtener mas pesos que la ruta A” a **evitar quedarse corto en obligaciones antes del siguiente ingreso confirmado**.
- Es **read-only por defecto**. No opera saldos, no persigue rendimiento y no requiere scopes de escritura para el valor principal.
- Su unidad de explicacion es una **prueba de cobertura por fecha**, no un consejo de inversion: “con lo disponible confirmado se cubren A y B; C depende del pago estimado del dia X”.
- Los escenarios se activan por incertidumbres del trabajador independiente (retraso de factura, ingreso irregular, tipo de cambio), con limites y consecuencias visibles.
- Cada usuario controla sus datos de obligaciones/pagos esperados; no clasificar contactos o conceptos como hechos sin confirmacion.

Esto no es una idea “groundbreaking” garantizada: es una apuesta concreta que debe probarse con entrevistas y una demo frente a CFO Agentico. Lo defendible seria la calidad de la garantia limitada, la UX para entender saldo comprometido/libre y evidencia de que reduce errores/sorpresas, no la etiqueta “agentico”.

## Que implementar, en orden

### Fase 0 — Poner el proyecto en verdad

1. [x] Actualizar README/checklist y separar completado, pendiente y entrante.
2. [x] Documentar “Saldo seguro” como propuesta; validar con freelancers y ajustar el producto sigue pendiente.
3. [ ] Conseguir schemas actuales sanitizados y confirmar resources/templates/prompts. El snapshot estático está archivado, pero no sustituye una exportación actual; no invocar operaciones para averiguarlo.

### Fase 1 — Conector de solo lectura fiable

1. Reemplazar el JSON-RPC improvisado por un cliente MCP con OAuth/transport/session administrados.
2. Implementar solo una lista minima de lectura necesaria para el caso de uso: balances, transacciones (paginado/filtrado) y, si el usuario lo elige, redes o detalle de bovedas. Evitar leer contactos/direcciones por defecto.
3. Traducir los activos reales a un modelo de dominio extensible (`USDC`, `USDT`, `COLt`, etc.), cantidades como Decimal/cadenas decimal y fuente/timestamp; no convertir `USD`/`COP` fiat en equivalentes ficticios.
4. Contrato tests con snapshots anonimizados del catalogo actual; errores OAuth, scopes insuficientes, paginacion, stale data y precision.

### Fase 2 — El valor distintivo

1. Agregar obligaciones y cobros esperados como entradas confirmadas por el usuario (sin requerir scraping de correo/facturas para el MVP).
2. Calcular el saldo comprometido y libre por fecha, con aritmetica Decimal determinista.
3. Probar estres de retraso de pagos y FX por rangos. Separar observado, confirmado por usuario y pronosticado.
4. Renderizar un comprobante comprensible con cobertura, shortfall, horizonte y razones; probar con freelancers y ajustar antes de llamarlo producto.

### Fase 3 — Terminar y asegurar el prototipo

1. Implementar la `Bandeja` o retirar esa interaccion del MVP read-only; quitar los skips solo al pasar los tests.
2. Integrar `origin/visualizacion` despues de revisar conflictos, conservar fixtures etiquetados y asegurar que no presenta simulaciones como live.
3. Reducir el `Auditor Rojo` a afirmaciones respaldadas: no decir “prompt injection bloqueado” si el objetivo no esta conectado al agente real.
4. Solo despues de pruebas de solo lectura, decidir si un flujo optativo de cotizacion merece fase futura. Toda cotizacion y confirmacion se presenta para aprobacion de Belo; ningun “permitir siempre” local elimina ese paso.

## Criterios de salida antes de cualquier operacion real

- No hay operaciones en modo solo lectura; listado/estado y cotizacion se mantienen separados.
- No se envia una confirmacion si destino, moneda, monto, comision o cotizacion cambiaron.
- Timeout de confirmacion conduce a `belo_get_transaction`, nunca a un segundo movimiento ciego.
- Tests demuestran que un saldo/ingreso estimado no se trata como confirmado ni se presenta como dinero disponible.
- El consentimiento para terminos Pix, OAuth, un quote y un pago son actos distintos.
- Un experto de Belo confirma scopes, rails/monedas disponibles y entorno de prueba.

## Fuentes de competencia

- [CFO Agentico README](https://github.com/ingrevelo/cfo-agentico), [arquitectura](https://github.com/ingrevelo/cfo-agentico/blob/main/docs/arquitectura.md), [decisiones](https://github.com/ingrevelo/cfo-agentico/blob/main/docs/decisiones.md), [estado](https://github.com/ingrevelo/cfo-agentico/blob/main/docs/estado.md) y [catalogo MCP](https://github.com/ingrevelo/cfo-agentico/blob/main/docs/belo-mcp/tools.md).
- [Candado README](https://github.com/davidblas5000/candado-banca-agentica).
- [Belopets README](https://github.com/Islas-Kryga/belopets).
- [Belo Llavero README](https://github.com/NicoRLasso/30x_belo_llavero).
- [Llega README](https://github.com/giovanny4561/llega).
- [Mandato README](https://github.com/giovanny4561/mandato-blinka).
