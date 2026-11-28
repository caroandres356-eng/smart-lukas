# banco/

Adaptadores de `BancoPort`, `MercadoPort` y `Reloj`. El resto del código los obtiene con `banco/fabrica.py`.

| Archivo | Qué hace |
|---|---|
| `fabrica.py` | Elige adaptador según `BANCO_MODO` (`fakes`, `simulado`, ...). |
| `simulado.py` | Banco simulado (`fuente="simulado"`). |
| `belo_mcp.py` | Adaptador del MCP de Belo (caller inyectable). |
| `belo_api.py` | Adaptador REST de Belo (`httpx`). |
| `mercado.py` | TRM real vía Socrata con caché y fallbacks. |
| `reloj.py` | Reloj simulado para la demo. |
| `registro.py` | Registro SQLite de operaciones (idempotencia). |
| `mandatos.py` | Mandatos firmados estilo AP2. |
| `datos/` | Caché de TRM. |

- **Tests:** `test_banco_simulado`, `test_belo_adaptadores`, `test_contrato_banco`, `test_esqueletos_conectores`, `test_mandatos`, `test_mercado_socrata`, `test_reloj_registro`.
- **Estado:** simulado real; Belo MCP/API pendientes de credenciales.
