# almacen/

Persistencia con SQLAlchemy. `DATABASE_URL` (por defecto SQLite en `almacen/lukas.db`). Montos como texto `Decimal`.

| Archivo | Qué hace |
|---|---|
| `modelos_db.py` | Tablas: usuarios, tokens_belo, politicas (versionadas), cobros_esperados, compromisos, metas, bitacora, avisos_enviados. |
| `cifrado.py` | `cifrar`/`descifrar` con Fernet y `CIFRADO_LLAVE`; `generar_llave()`. Sin llave no guarda tokens. |
| `repositorio.py` | `Repositorio` (CRUD) y `crear_repositorio()`. |

```python
repo = crear_repositorio("sqlite:///:memory:", llave=generar_llave())
u = repo.obtener_o_crear_usuario("123")
repo.guardar_politica(u.id, dict(colchon="500"))  # versión 1, 2, ...
repo.marcar_aviso(u.id, "cobro:7")                # True la primera vez
```

- **Depende de:** `sqlalchemy`, `cryptography`. **La usan:** bot, agente, servidor (futuro).
- **Tests:** `tests/test_almacen.py`. **Estado:** real (local, sin red).
