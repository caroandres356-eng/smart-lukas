# fakes/

Dobles de prueba que cumplen los puertos leyendo `fixtures/`. Compartido: no cambiar sin avisar.

| Archivo | Qué hace |
|---|---|
| `fakes.py` | Banco, mercado y reloj falsos basados en fixtures. |

- **La usan:** `banco/fabrica.py` (modo `fakes`) y los tests. **Estado:** simulado.
