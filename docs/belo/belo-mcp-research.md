# Belo MCP: investigacion y decisiones de producto

Ultima verificacion: 2026-11-28. Este documento registra hechos observados, limites de la prueba y decisiones para Smart Lukas. No contiene credenciales, tokens, identificadores OAuth ni datos de cuenta.

## Resumen

- Endpoint MCP indicado por Belo: `https://b2b.belo.app/mcp`.
- El endpoint exige OAuth. Se leyo el metadata publico y se completo una autorizacion de solo lectura.
- Cloudflare bloqueo una peticion MCP directa desde un cliente HTTP de investigacion con error `1010 browser_signature_banned`. No se debe repetir desde esa huella. La conexion MCP administrada por VS Code funciona; la lista de tools se inspecciono sin invocarlas.
- VS Code mostro “Dynamic Client Registration not supported”, aunque el metadata OAuth anuncia un endpoint DCR. El endpoint de registro acepto un cliente publico con los redirect URIs que solicito VS Code; el client ID se entrego al usuario y no se guarda en el repo.
- La conexion visible en VS Code expone 18 nombres `belo_*`. La lista y resumen de argumentos se contrastaron con el snapshot publico de herramientas de `ingrevelo/cfo-agentico`, fechado el 2026-11-28 y documentado por su equipo como verificado contra `tools/list`. No se invocaron herramientas ni se leyeron datos de cuenta en esta sesion.
- **Resources, resource templates y prompts siguen sin inventariar.** VS Code Copilot no los muestra automaticamente como un explorador de resources.
- La lista de features de Belo incluida mas abajo viene del texto de su pagina compartido por el equipo, no debe confundirse con un catalogo MCP validado.
- El concepto inicial de Smart Lukas se solapa directamente con otros proyectos publicos del mismo reto. Ver [estado y diferenciacion](status-and-positioning.md).
- Smart Lukas no debe duplicar el panel de saldo, el exchange, los rendimientos, las tarjetas ni la aprobacion de Belo.

## Prueba de conectividad y OAuth

### Hechos observados

| Prueba | Resultado |
|---|---|
| `GET https://b2b.belo.app/mcp` sin credenciales | `401 unauthenticated`; incluye `WWW-Authenticate` con metadata de recurso protegido. |
| `GET https://b2b.belo.app/.well-known/oauth-protected-resource` | `200`; identifica el recurso, el authorization server y scopes del recurso. |
| `GET https://bifrost.belo.app/.well-known/oauth-authorization-server` | `200`; anuncia authorization code, refresh token, PKCE `S256`, registro dinamico y clientes publicos (`token_endpoint_auth_methods_supported: ["none"]`). |
| `POST https://bifrost.belo.app/oauth/register` | `201` al registrar un cliente publico (`token_endpoint_auth_method: none`) con los redirect URIs `http://127.0.0.1:33418` y `https://vscode.dev/redirect` requeridos por el dialogo de VS Code. No se creo ni se obtuvo un client secret. |
| OAuth en Belo | Se autorizo una sesion de lectura. La pantalla separo claramente los permisos de consulta; no se autorizaron scopes de escritura. |
| Cliente MCP Copilot en VS Code | Configurado por el usuario como `Belo-mcp`, HTTP a `/mcp`, tools `["*"]`; el usuario indica que ya ve las tools. |
| Peticion MCP directa desde el script de investigacion | Cloudflare devolvio `403 Error 1010: browser_signature_banned`, antes de que el servidor MCP respondiera. Su respuesta dice `Do not retry` y `owner_action_required`; no repetir desde esa huella. |
| Invocacion de tools MCP / lectura de datos / acciones financieras en esta revision | No se hicieron. |

El token se mantuvo en memoria durante la prueba y el proceso termino; no se imprimio ni se guardo en el repositorio. La cuenta y sus datos no se consultaron. Una autorizacion OAuth de lectura no es una aprobacion de transaccion.

### Metadata publicada por el servidor

Metadata del recurso protegido:

- Recurso: `https://b2b.belo.app`
- Authorization server: `https://bifrost.belo.app`
- Bearer token: transporte por header
- Scopes anunciados por el recurso:
  `account:read`, `cards:read`, `cards:write`, `contacts:read`,
  `deposits:read`, `end-users:read`, `end-users:write`,
  `payments:read`, `payments:write`, `pix:read`, `pix:write`,
  `swaps:execute`, `transactions:read`, `transfers:initiate`,
  `transfers:read`, `vaults:read`, `vaults:write`.

El metadata del authorization server anuncia `offline_access` como scope soportado, mientras que el metadata del recurso anuncia los scopes de producto anteriores. La pantalla de consentimiento de Belo fue la fuente visible para elegir permisos de consulta; confirmar con Belo como se relacionan estos dos metadatos antes de implementar una solicitud de scopes definitiva.

### VS Code y client ID

El dialogo de VS Code no estaba pidiendo un access token: solicitaba el **client ID OAuth** de una aplicacion registrada. No se debe inventar un token ni pegar contrasenas o codigos de autorizacion. Para esta conexion se registro mediante el DCR oficial un cliente publico y se le dio su identificador al usuario por la conversacion; se omite deliberadamente de este archivo. El identificador no es un token ni un secreto. La configuracion Copilot nativa tambien admite el campo plano `oauthClientId` cuando hace falta un cliente pre-registrado.

### Permisos de consulta mostrados en el consentimiento

La pantalla de Belo mostro estos grupos de lectura:

- Saldo y datos de la cuenta.
- Contactos guardados.
- Depositos y datos para depositar.
- Busqueda de destinatarios de Pix y precio de un pago.
- Historial de transacciones.
- Transferencias.
- Alcancias y rendimiento de cada una.

No se deben solicitar scopes de escritura para descubrir schemas. Las tools de escritura pueden describirse en el catalogo, pero probarlas requiere un sandbox o cuenta de prueba y una aprobacion separada.

## Catalogo MCP: tools visibles y cautelas

El usuario compartio la lista visible en VS Code; los 18 nombres coinciden con el snapshot publico de herramientas de Belo citado al final de este documento. La descripcion y los argumentos de abajo son resumen de ese snapshot, no una llamada en vivo durante esta revision. `*` marca argumento requerido segun dicho catalogo. Los `inputSchema` completos del snapshot (JSON Schema 2020-12) estan preservados en [belo-mcp-input-schemas.json](belo-mcp-input-schemas.json); no son una exportacion en vivo de esta conexion.

### Solo lectura (11)

| Tool exacta | Funcion | Argumentos del snapshot |
|---|---|---|
| `belo_get_balances` | Saldos; incluye rendimiento y ganancias por moneda. | Ninguno. |
| `belo_list_transactions` | Historial filtrable y paginado. | `currency`, `from`, `to`, `type`, `page`, `limit` (opcionales). |
| `belo_get_transaction` | Estado y detalle de una transaccion. | `transactionId`* (UUID). |
| `belo_get_transfer_networks` | Redes, limites y comisiones para una moneda. | `currency`*. |
| `belo_list_contacts` | Buscar contactos/direcciones guardados. | `search`, `addressType` (opcionales). |
| `belo_get_contact` | Detalle de un contacto. | `contactId`*. |
| `belo_get_deposit_addresses` | Direcciones para recibir fondos. | `currency` (opcional). |
| `belo_list_vaults` | Listar alcancias/bovedas. | `currencyCode` (opcional). |
| `belo_get_vault` | Detalle de una boveda y su rendimiento. | `vaultId`* (string de digitos). |
| `belo_get_pix_payout_price` | Precio referencial para Pix. | `brlAmount` (opcional). |
| `belo_find_pix_recipient` | Consultar titular de una llave Pix. | `address`*. |

### Cotizacion/preparacion (3; pueden crear una cotizacion y no son llamadas puramente de lectura)

| Tool exacta | Funcion | Argumentos del snapshot |
|---|---|---|
| `belo_preview_swap` | Cotizar una conversion; devuelve cotizacion con vigencia. | `pairCode`*, `quoteAmount`*, `quoteCurrency`*, `type`* (`BUY`/`SELL`). |
| `belo_preview_transfer` | Cotizar transferencia, retiro o envio por red compatible. | `address`*, `addressType`*, `currency`*, `quoteAmount`*, `quoteCurrency` (opcional). |
| `belo_preview_pix_payout` | Cotizar un pago Pix y mostrar destinatario/comision. | `address`*, `amount`*. |

### Aceptacion legal (1)

| Tool exacta | Funcion | Argumentos del snapshot |
|---|---|---|
| `belo_accept_pix_payout_terms` | Registra aceptacion de terminos de Pix; no mueve fondos, pero es una accion legal. | `acceptedTerms`* (solo `true`), `requestId`, `waitForApproval` (opcionales). |

### Confirmacion de movimiento (3; pueden iniciar operaciones irreversibles)

| Tool exacta | Funcion | Argumentos del snapshot |
|---|---|---|
| `belo_confirm_swap` | Confirma una conversion cotizada. | `transactionId`*, `waitForApproval` (opcional). |
| `belo_confirm_transfer` | Confirma una transferencia cotizada. | `transactionId`*, `waitForApproval` (opcional). |
| `belo_confirm_pix_payout` | Confirma un pago Pix cotizado. | `transactionId`*, `waitForApproval` (opcional). |

Los nombres, descripciones, enums, permisos, anotaciones MCP y schemas completos deben contrastarse con el catalogo vigente de la conexion antes de implementarlos. El snapshot publico enlazado abajo contiene `inputSchema` y `outputSchema`; no se duplica aqui para evitar una copia voluminosa y desactualizable.

**Resources, resource templates y prompts:** estado no inventariado. Que Copilot no los muestre no demuestra que el servidor no los publique. Se necesita un cliente/inspector que pueda ejecutar las operaciones de listado protocolarias sin leer resources privados.

### Suposiciones obsoletas presentes en el adaptador de Smart Lukas

`banco/belo_mcp.py` asigna a los metodos de `BancoPort` estos nombres estaticos:

| Supuesto del repo | Estado |
|---|---|
| `get_balances` | Nombre inventado en el prototipo. El nombre MCP visible es `belo_get_balances`. |
| `get_quote` | No existe en la lista visible. La cotizacion de cambio pasa por `belo_preview_swap`; pagos/transfers tienen otras tools preview. |
| `get_yields` | No existe en la lista visible. El rendimiento aparece asociado a balances/bovedas; no hay una tool de yield separada entre las 18. |
| `execute_transaction` | No existe en la lista visible. El flujo usa tools `belo_preview_*` y luego `belo_confirm_*`, seguida de consulta de estado. |
| `list_transactions` | Se parece al nombre real, pero el MCP usa `belo_list_transactions` y un schema que falta mapear. |

El adaptador actual envia `tools/call` por HTTP directamente y no implementa OAuth ni una sesion MCP. Sus tests con mocks validan sus propias suposiciones, no la compatibilidad con el servidor Belo. No usar `BANCO_MODO=mcp` con una cuenta real ni corregir nombres de forma aislada: sustituirlo por un cliente MCP que maneje OAuth/sesion y un adaptador basado en los schemas reales.

El MCP modela el movimiento como una cotizacion con id y una confirmacion separada. Si la confirmacion termina en `awaiting_approval`, la persona aun debe autorizarla en Belo; despues se consulta `belo_get_transaction`. El identificador de transaccion del proveedor no es intercambiable con el id local de `Operacion`. Tras timeout, consultar estado antes de reintentar o declarar exito.

### Limitaciones reportadas en el catalogo publico

El proyecto publico que documento el snapshot del servidor reporta estos limites, a confirmar con Belo antes de convertirlos en contratos de producto:

- Las bovedas se consultan, pero desde esta conexion no se pueden fondear ni vaciar.
- El MCP no ofrece pagos programados/recurrentes ni cobros entrantes.
- Los retiros a banco y pagos Pix tienen rieles/monedas concretos. No asumir que `COP`, `ARS` o `USD` fiat estan disponibles; Belo usa activos como `USDC`, `USDT` y tokens locales como `COLt`/`ARGt`.
- La confirmacion requiere aprobacion de la persona en Belo o en el link de Belo; OAuth no aprueba pagos.
- Una cotizacion vence y, en el flujo por link, el precio puede actualizarse. El resultado final debe venir del estado final de la transaccion.
- La idempotencia usa el id de transaccion de Belo; confirmar de nuevo puede devolver la respuesta original. Para saber el estado actual se consulta `belo_get_transaction`.

No ejecutar `belo_accept_pix_payout_terms` durante inspeccion: aceptar terminos es una decision explicita del cliente. No invocar `belo_preview_*` para enumerar tools: las cotizaciones pueden crear registros y requieren permisos de operacion.

## Superficie de producto Belo y espacio para Smart Lukas

El texto de la pagina de Belo compartido por el equipo anuncia:

| Feature de Belo | Implicacion para Smart Lukas |
|---|---|
| Login y conexion de cuenta | Usar OAuth de Belo; no pedir ni almacenar credenciales de Belo. |
| `account.balances` / Check balances | No construir otro visor de saldos como propuesta central. |
| `account.yields` / Earn returns | No competir con el producto de rendimiento; consultar terminos reales antes de incorporarlos a un plan. |
| Account Activity | No duplicar un historial generico de movimientos. |
| `exchange.fx` / Currency exchange | No ser solo un wrapper de cambio de moneda. |
| Fiat on/off-ramp y crypto Out US & EU | Tratar como capacidades del proveedor; confirmar disponibilidad para el usuario y jurisdiccion. |
| Manage card: emitir, usar y congelar | No construir otro gestor de tarjetas. |
| Approve transactions | No sustituir ni intentar evitar la confirmacion de Belo. |

El sitio publico `www.belo.app` que se pudo recuperar solo mostro un selector de paises. La raiz B2B no se pudo inspeccionar desde esta sesion. La tabla anterior conserva el texto de features suministrado por el equipo y no es una auditoria independiente de toda la web o de disponibilidad por pais.

### Diferenciador recomendado

Posicionar Smart Lukas como **planificador de caja para trabajo independiente**, no como agente que opera productos financieros:

1. La persona declara ingresos esperados, gastos y fechas limite. El producto los convierte en un calendario de liquidez comprensible.
2. Protege primero compromisos que la persona elige (por ejemplo, arriendo, impuestos estimados y colchon). Solo analiza el dinero restante.
3. Compara opciones disponibles en Belo con costos, cotizacion y vigencia reales; si el rendimiento, disponibilidad o comision no se puede comprobar, no lo supone.
4. Muestra escenarios adversos utiles para decidir: pago de cliente retrasado, gasto inesperado o variacion del cambio. La medida principal es si se cubren los compromisos, no solo el mayor saldo proyectado.
5. Despues de una operacion liquidada, concilia el resultado real y explica diferencias contra el plan. No llama “ahorro” a una proyeccion.

La rama `visualizacion` ya explora escenarios de variacion del dolar y punto de equilibrio. Proyectos publicos de este mismo reto ya proponen CFO para freelancers, reservas fiscales, compromisos, FX y autonomia por politicas. Ver el analisis comparativo en [estado y diferenciacion](status-and-positioning.md). No presentar la idea inicial ni sus graficas como groundbreaking.

## Garantias eticas y de producto

- **Solo lectura por defecto.** Solicitar permisos de escritura unicamente cuando una funcion concreta los necesite, explicar por que y permitir revocarlos.
- **Doble control intacto.** Una regla local “auto” nunca significa que Smart Lukas suplanta la aprobacion de Belo. Cada operacion debe seguir el mecanismo de consentimiento y confirmacion que Belo exija.
- **Confirmacion especifica.** Antes de cualquier operacion, presentar monto, moneda, destino, comision, tasa y vencimiento de la cotizacion, cuando el schema real permita obtenerlos.
- **Fail closed.** Si la politica, saldo, cotizacion o estado de ejecucion no se puede verificar, no enviar ni repetir la operacion automaticamente.
- **Sin promesas de rendimiento o tipo de cambio.** Diferenciar simulacion, proyeccion y resultado liquidado; exponer costos, disponibilidad y riesgos.
- **Sin consejos fiscales presentados como hechos.** Los porcentajes de impuestos son inputs del cliente, no calculos tributarios certificados.
- **Trazabilidad minimizada.** Guardar una explicacion y el identificador de operacion necesario; no guardar OAuth tokens, codigos OTP, contactos completos ni saldos privados en logs o fixtures.
- **No probar acciones de escritura con “saldo cero”.** Un intento podria crear una orden, aprobacion pendiente o efecto lateral. Para probar escrituras se requiere sandbox/cuenta de prueba, permiso explicito de escritura y casos de prueba acordados con Belo.

## Siguientes pasos para un agente que retome esto

1. Guardar una exportacion sanitizada de los schemas actuales de `Belo-mcp` y, con un cliente compatible, averiguar si expone resources, resource templates o prompts. No guardar datos privados ni tokens.
2. Confirmar con Belo el flujo de cotizacion, aprobacion, expiracion, estado final, idempotencia, comisiones, activos/rieles por pais y scopes por tool.
3. Sustituir las suposiciones en `banco/belo_mcp.py` por el cliente/transporte soportado y schemas reales. Mantener pruebas de contrato con fixtures anonimizados; las pruebas mock no prueban conectividad.
4. Probar lectura solo con datos minimos y consentimiento. Probar cotizaciones/aceptacion de terminos/confirmaciones en sandbox o prueba acordada con Belo; no usar una cuenta vacia como sustituto de sandbox.
5. Priorizar valor de producto distinto de un CFO generico; explicitar hipotesis y validarlas con freelancers antes de ampliar el agente.
6. Mantener esta nota actualizada con fecha y distinguir “observado”, “documentado por Belo”, “aportado por el equipo” y “todavia supuesto”.

## Fuentes

- Guia adjunta de conexion MCP de Belo: `belo-mcp.md` en los archivos de la conversacion.
- Endpoint y metadata consultados el 2026-11-28: `https://b2b.belo.app/mcp`, `https://b2b.belo.app/.well-known/oauth-protected-resource` y `https://bifrost.belo.app/.well-known/oauth-authorization-server`.
- Catalogo publico de 18 tools con schemas, documentado por un equipo del mismo hackathon como contrastado con `tools/list`: [tools.md](https://github.com/ingrevelo/cfo-agentico/blob/main/docs/belo-mcp/tools.md) y [tools.json](https://github.com/ingrevelo/cfo-agentico/blob/main/docs/belo-mcp/tools.json), snapshot generado el 2026-11-28. Se copio solo la estructura de `inputSchema` a [belo-mcp-input-schemas.json](belo-mcp-input-schemas.json), sin outputs ni datos de cuenta. Es referencia estatica; no se invocaron tools en esta sesion.
- Copy de features de la web B2B: proporcionado por el equipo en la conversacion; la raiz B2B no fue accesible desde este entorno.
- Codigo existente: `banco/belo_mcp.py`, `banco/fabrica.py`, `core/puertos.py`, `core/modelos.py`, `motor/rutas.py`, `motor/decisor.py` y `banco/mandatos.py`.
