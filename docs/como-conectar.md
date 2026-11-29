# Cómo conectar Smart Lukas para pruebas end-to-end

No pegues tokens, claves, códigos OAuth ni datos de cuenta en el chat o el repositorio. Guárdalos solo en
`.env` local, que está excluido de Git.

## 1. Lo necesario para probar Belo real desde la aplicación

El MCP administrado por VS Code ya respondió a consultas reales de solo lectura. Eso no inicia sesión en
Smart Lukas: la aplicación tiene su propio OAuth y necesita su propia configuración.

| Variable | Qué poner y dónde obtenerlo |
|---|---|
| `BANCO_MODO` | `mcp`. |
| `BELO_MCP_URL` | `https://b2b.belo.app/mcp`. |
| `BELO_OAUTH_CLIENT_ID` | Opcional. Déjalo vacío: el SDK registra automáticamente un cliente OAuth público por DCR con el callback de Smart Lukas. Si ya tienes un ID público registrado con ese callback, puedes configurarlo. No uses el de VS Code. |
| `BELO_OAUTH_CLIENTE_RUTA` | Opcional. Metadata DCR persistente; localmente usa `~/.smart-lukas/oauth_cliente.json`. En Render el blueprint la ubica en `/var/data/oauth_cliente.json`. |
| `PUBLIC_BASE_URL` | En desarrollo local: `http://127.0.0.1:8080`; el callback exacto que debe admitir el cliente OAuth es `http://127.0.0.1:8080/oauth/belo/callback`. Abre el enlace de Telegram en un navegador de la misma computadora. Si se prueba desde otro dispositivo, hace falta una URL HTTPS accesible desde ese dispositivo y registrar su callback exacto. |
| `CIFRADO_LLAVE` | Una clave Fernet generada localmente. En la raíz del proyecto y con `.venv` activo, ejecuta `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` y pega la salida solo en `.env`. Si se pierde, los tokens guardados no se podrán descifrar. |
| `BELO_ESCRITURA_HABILITADA` | `false`. No habilitar escrituras para estas pruebas. |

La app solicita scopes de consulta (`account:read`, `transactions:read`, `contacts:read`, `deposits:read`,
`transfers:read`, `vaults:read`) y `offline_access` para renovar la sesión. No solicita scopes de escritura.
En la pantalla de Belo acepta solo lectura. El OAuth de VS Code y el de Smart Lukas son sesiones distintas.

### Registro automático

No necesitas solicitar un client ID a soporte. Al abrir el enlace `/conectar`, el SDK hace DCR para un cliente
público sin secreto y registra el callback exacto `<PUBLIC_BASE_URL>/oauth/belo/callback`. El metadata queda
en `BELO_OAUTH_CLIENTE_RUTA` o, por defecto, fuera del repositorio en `~/.smart-lukas/oauth_cliente.json`.
No borres ese archivo después de autorizar: se reutiliza entre usuarios y reinicios para evitar duplicados.
El client ID anterior de VS Code no es necesario ni debe copiarse.

### Valores que van en `.env`

Después de copiar `.env.example` a `.env`, deja así los parámetros para probar el flujo real de lectura y
Telegram local:

```dotenv
BANCO_MODO=mcp
BELO_MCP_URL=https://b2b.belo.app/mcp
# dejar vacío: DCR automático del cliente de Smart Lukas
BELO_OAUTH_CLIENT_ID=
PUBLIC_BASE_URL=http://127.0.0.1:8080
PORT=8080
CIFRADO_LLAVE=<salida local de Fernet>
BELO_ESCRITURA_HABILITADA=false
TELEGRAM_BOT_TOKEN=<token privado de @BotFather>
TELEGRAM_MODO=polling
LLM_PROVEEDOR=ninguno
LLM_API_KEY=
DATABASE_URL=sqlite:///almacen/lukas.db
```

No escribas literalmente los textos entre `< >`: sustitúyelos por los valores obtenidos. La llave Fernet se
genera localmente; el token de Telegram se obtiene creando un bot con `@BotFather` y `/newbot`. No envíes
ninguno de esos valores en el chat.

## 2. Lo necesario para probar Telegram real

- En Telegram, abre `@BotFather`, usa `/newbot` y guarda el token que entrega directamente en
  `TELEGRAM_BOT_TOKEN` dentro de `.env`.
- Usa `TELEGRAM_MODO=polling`; es el único modo integrado con el servidor actual. No configures webhook.
- Deja `LLM_PROVEEDOR=ninguno` para probar `/saldo` y `/cobros` con Belo real: estos comandos fijos funcionan
  sin IA y evitan enviar datos financieros a otro proveedor.
- Para probar también el lenguaje libre, usa una **segunda pasada** en modo simulado: cambia a
  `BANCO_MODO=simulado`, elige `LLM_PROVEEDOR=gemini` y guarda una `LLM_API_KEY` de
  [Google AI Studio](https://aistudio.google.com/apikey). El código usa `gemini-3.8-flash` por defecto;
  pon un modelo disponible en `LLM_MODELO` si tu cuenta ya no lo admite. El proveedor recibe los mensajes
  y resultados simulados de la prueba, nunca los de la cuenta real.
- La app lee `LLM_PROVEEDOR`, `LLM_API_KEY` y `LLM_MODELO`; las variables antiguas `IA_PROVEEDOR` y
  `IA_API_KEY` no configuran el agente.
- Si prefieres otro proveedor, las llaves se obtienen en [Groq](https://console.groq.com/keys),
  [DeepSeek](https://platform.deepseek.com/api_keys) o
  [Anthropic](https://console.anthropic.com/settings/keys). Anthropic requiere además un `LLM_MODELO`
  habilitado en esa cuenta.

## 3. Preparar y arrancar

1. Copia `.env.example` a `.env`.
2. Pon las variables de las secciones anteriores. La base local puede quedarse como
   `DATABASE_URL=sqlite:///almacen/lukas.db`.
3. Activa el entorno e inspecciona la configuración; el validador nunca imprime valores:

   ```sh
   source .venv/bin/activate
   python scripts/arrancar.py --validar
   ```

4. Cuando diga `OK`, arranca la aplicación:

   ```sh
   python scripts/arrancar.py
   ```

5. Desde Telegram Desktop/Web en esa misma computadora, envía `/start`: deben aparecer botones de navegación.
   Pulsa `/conectar`, autoriza solo lectura en Belo y al volver prueba `/saldo` y `/cobros`. Esta es la única
   parte que requiere intervención humana; no hay credenciales de Belo en los tests automatizados.
6. Si falla, comparte solo el texto del error después de quitar códigos, URLs con parámetros, nombres,
   importes y cualquier otro dato de cuenta. No compartas el `.env`.

## 4. Qué se puede y qué no se puede probar

- `python scripts/probar_sin_credenciales.py` verifica el recorrido simulado Telegram → agente → motor →
  banco, la bandeja de aprobación, el webhook simulado, los endpoints `/tareas/*` y el envío con Telegram falso, sin red ni credenciales.
- Las lecturas reales de Belo desde la aplicación requieren completar los pasos 1–5 y el consentimiento humano.
  Esa prueba aún no se ha ejecutado: configura `CIFRADO_LLAVE` y `PUBLIC_BASE_URL`; `BELO_OAUTH_CLIENT_ID`
  es opcional porque se usa DCR, y `TELEGRAM_BOT_TOKEN` debe estar disponible en el entorno de ejecución.
  La prueba offline no sustituye esta comprobación.
- Las operaciones de dinero no se prueban contra la cuenta real. No se invocan `belo_preview_*`,
  confirmaciones ni `belo_accept_pix_payout_terms`; esos flujos se validan con el banco simulado/fakes.
- El LLM con cuenta real no se activa para esta prueba, para no enviar saldos o movimientos a un tercero.
- La UI web todavía no tiene autenticación por persona; no conectes ahí una cuenta real ni la publiques
  como servicio multiusuario.
