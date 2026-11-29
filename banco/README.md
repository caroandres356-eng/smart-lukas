# banco/

Adaptadores de `BancoPort`, `MercadoPort` y `Reloj`. El resto del código los obtiene con `banco/fabrica.py`.

| Archivo | Qué hace |
|---|---|
| `fabrica.py` | Elige adaptador según `BANCO_MODO`; `obtener_banco_belo()` entrega `BeloMcpBanco` (sobre `BeloSimulado` en simulado, MCP real en `mcp`); reloj real (`RelojReal`) en `api`/`mcp`. Tests: `test_fabrica.py`. |
| `simulado.py` | Banco simulado (`fuente="simulado"`). |
| `belo_mcp.py` | `BeloMcpBanco` sobre `mcp_cliente`: 11 tools de lectura + preview y confirm de escritura (apagada salvo `BELO_ESCRITURA_HABILITADA=true`). Tests: `test_belo_mcp.py`. |
| `belo_simulado.py` | `BeloSimulado`: imita las 18 tools `belo_*` (contactos, redes con comisiones distintas, bóvedas, depósitos de clientes, preview → confirm → `awaiting_approval` → `aprobar()`), idempotente. Se pasa como `cliente=` a `BeloMcpBanco`. Tests: `test_belo_simulado.py`. |
| `mcp_cliente.py` | Cliente MCP (SDK `mcp`, Streamable HTTP) con OAuth 2.1 PKCE, cliente público, scopes de lectura; tokens cifrados vía `almacen/`. `ClienteMcp.llamar_tool[_sync]`, `crear_autenticacion`, `AlmacenTokensMcp`. |
| `belo_api.py` | Adaptador REST de Belo (`httpx`). |
| `mercado.py` | TRM real vía Socrata con caché y fallbacks. |
| `reloj.py` | Reloj simulado para la demo. |
| `registro.py` | Registro SQLite de operaciones (idempotencia). |
| `mandatos.py` | Mandatos firmados estilo AP2. |
| `datos/` | Caché de TRM. |

- **Tests:** `test_banco_simulado`, `test_belo_simulado`, `test_belo_adaptadores`, `test_contrato_banco`, `test_esqueletos_conectores`, `test_mandatos`, `test_mcp_cliente`, `test_mercado_socrata`, `test_reloj_registro`.
- **Estado:** simulado real; Belo MCP/API pendientes de credenciales.
