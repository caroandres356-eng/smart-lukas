# almacen/

Persistencia con SQLAlchemy. `DATABASE_URL` (por defecto SQLite en `almacen/lukas.db`). Montos como texto `Decimal`.

| Archivo | Qué hace |
|---|---|
| `modelos_db.py` | Tablas: usuarios, tokens_belo, politicas (versionadas), cobros_esperados, compromisos, metas, bitacora, avisos_enviados. |
| `modelos_db.py` (`ConfigApp`) | Tabla `config_app`: valores cifrados de la app (cliente OAuth DCR); `Repositorio.guardar_config`/`leer_config`. |
| `cifrado.py` | `cifrar`/`descifrar` con Fernet y `CIFRADO_LLAVE`; `generar_llave()`. Sin llave no guarda tokens. |
| `repositorio.py` | `Repositorio` (CRUD), `crear_repositorio()`, `crear_engine()` y `normalizar_url()`. SQLite por defecto; `postgresql+psycopg://` (incl. socket `/cloudsql/...`) con `pool_pre_ping`. Tests: `test_almacen_postgres.py`. |

```python
repo = crear_repositorio("sqlite:///:memory:", llave=generar_llave())
u = repo.obtener_o_crear_usuario("123")
repo.guardar_politica(u.id, dict(colchon="500"))  # versión 1, 2, ...
repo.marcar_aviso(u.id, "cobro:7")                # True la primera vez
repo.avisos_enviados(u.id)                  # {clave: fecha} para el tope semanal
```

- **Depende de:** `sqlalchemy`, `cryptography`. **La usan:** bot, agente, servidor (futuro).
- **Tests:** `tests/test_almacen.py`. **Estado:** real (local, sin red).

- **`TokenWeb` (tabla `tokens_web`)**: link mágico de `/web`. `Repositorio.crear_token_web(uid, minutos=10)` devuelve el token (solo se guarda su hash SHA-256); `canjear_token_web(token)` devuelve el `usuario_id` y lo invalida (None si es inválido, usado o vencido). Tests: `tests/test_web_sincronizada.py`.
