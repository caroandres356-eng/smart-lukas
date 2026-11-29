# banco/

Adaptadores de `BancoPort`, `MercadoPort` y `Reloj`. El resto del código los obtiene con `banco/fabrica.py`.

| Archivo | Qué hace |
|---|---|
| `fabrica.py` | Elige adaptador según `BANCO_MODO`; `obtener_banco_belo()` entrega `BeloMcpBanco` (sobre `BeloSimulado` en simulado, MCP real en `mcp`); reloj real (`RelojReal`) en `api`/`mcp`. Tests: `test_fabrica.py`. |
| `simulado.py` | Banco simulado (`fuente="simulado"`). |
| `belo_mcp.py` | `BeloMcpBanco` sobre `mcp_cliente`: tools de lectura y métodos de escritura condicionados por bandera. La autorización de entrega solo pide scopes de lectura; no habilita previews ni confirmaciones reales. Las tasas textuales terminadas en `%` se convierten a la fracción `Decimal` del dominio. Tests: `test_belo_mcp.py`. |
| `belo_simulado.py` | `BeloSimulado`: imita las 18 tools `belo_*` (contactos, redes con comisiones distintas, bóvedas, depósitos de clientes, preview → confirm → `awaiting_approval` → `aprobar()`), idempotente. Se pasa como `cliente=` a `BeloMcpBanco`. Tests: `test_belo_simulado.py`. |
| `mcp_cliente.py` | Cliente MCP (SDK `mcp`, Streamable HTTP) con OAuth 2.1 PKCE, cliente público y scopes de lectura; tokens cifrados vía `almacen/`. `FlujoOAuthMcp` cancela tareas al rechazar o expirar el consentimiento. |
| `belo_api.py` | Adaptador REST de Belo (`httpx`). |
| `mercado.py` | TRM real vía Socrata con caché y fallbacks. |
| `reloj.py` | Reloj simulado para la demo. |
| `registro.py` | Registro SQLite de operaciones (idempotencia). |
| `mandatos.py` | Mandatos firmados estilo AP2. |
| `datos/` | Caché de TRM. |

- **Tests:** `test_banco_simulado`, `test_belo_simulado`, `test_belo_adaptadores`, `test_contrato_banco`, `test_esqueletos_conectores`, `test_mandatos`, `test_mcp_cliente`, `test_mercado_socrata`, `test_reloj_registro`.
- **Estado:** simulado real; adaptador MCP y OAuth de la aplicación verificados con servidor falso. El MCP administrado por VS Code confirmó lecturas reales de solo lectura y el formato porcentual de las tasas; el OAuth de la aplicación y sus flujos `/saldo` y `/cobros` siguen pendientes. No se invocan previews ni escrituras.
