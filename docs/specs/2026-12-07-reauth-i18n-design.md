# Reautenticación y textos en inglés y español — Diseño

## Contexto

La integración guarda email y contraseña en la entrada de configuración y, cuando
el JWT caduca, vuelve a iniciar sesión con esas credenciales. Si el vecino cambia
la contraseña en el dashboard, el login falla para siempre: las entidades quedan
*no disponibles* y la única salida es eliminar la integración y volver a crearla
(no hay flujo de reautenticación). Además, los textos del formulario solo existen
en inglés (`translations/en.json`), aunque la mayoría de los vecinos usa Home
Assistant en español.

## Objetivos

- Cuando la autenticación falle de forma persistente, Home Assistant ofrece
  **reautenticar** desde la propia integración, sin borrar dispositivos ni
  historial.
- Los textos del formulario, errores y avisos existen en **inglés** y en
  **español de España** (`es`), y Home Assistant usa el idioma del usuario.

## Fuera de alcance

- Traducir nombres de entidades y dispositivos (decisión tomada en la
  conversación: siguen en español).
- Flujo de *reconfigure* (cambiar cuenta o email).
- Cambiar la cadencia de sondeo o el formato de la API.

## Restricciones

- Home Assistant 2024.1 o superior (requisito actual del README).
- Un cambio de autenticación debe mantener los tests en verde y `hassfest`.
- Los `unique_id` y los `entity_id` existentes no cambian.

## Enfoques considerados

1. **Reautenticación estándar de Home Assistant** (elegido): exponer
   `async_step_reauth` / `async_step_reauth_confirm` y lanzar
   `ConfigEntryAuthFailed` cuando la API rechaza las credenciales. Home Assistant
   detecta el fallo, abre el flujo y, al guardar, recarga la entrada.
2. Solo un flujo manual de *reconfigure*: obliga al usuario a buscarlo y no
   aparece cuando falla la autenticación. Peor experiencia y más código.
3. Mantener el borrado y alta manual: es el problema que se quiere resolver.

Para los textos solo hay una vía soportada por Home Assistant: `strings.json`
como fuente y un fichero por idioma en `translations/` (`en.json` y `es.json`).

## Diseño

### Detección del fallo

- `api.py` define `EliteAuthError`, que se lanza cuando:
  - `POST /auth/login` responde 401 o 403;
  - un `GET` responde 401 y, tras renovar el token, vuelve a responder 401.
- Los dos coordinadores convierten `EliteAuthError` en `ConfigEntryAuthFailed`.
  Home Assistant, al recibirlo en el primer refresco o en una actualización
  periódica, inicia la reautenticación y muestra el aviso al usuario.
- El 429 (límite de intentos) sigue siendo un fallo temporal (`UpdateFailed`):
  no debe pedir credenciales.

### Flujo de reautenticación (`config_flow.py`)

- `async_step_reauth` guarda el contexto y delega en `async_step_reauth_confirm`.
- `async_step_reauth_confirm` pide **solo la contraseña** (el email es el
  `unique_id` de la entrada y no cambia), muestra el email en la descripción y
  valida con `POST /auth/login` usando el mismo código que el alta.
- Si la validación es correcta: `async_update_reload_and_abort` sustituye la
  contraseña y recarga la entrada, que vuelve a arrancar con el token nuevo.
- Errores: `invalid_auth` y `cannot_connect`, igual que en el alta.
- Si la entrada ya no existe: aborta con `reauth_entry_not_found`.

### Textos

`strings.json` (inglés, canónico), `translations/en.json` y
`translations/es.json` con las mismas claves:

- `config.step.user`: título, descripción y etiquetas de email y contraseña.
- `config.step.reauth_confirm`: título, descripción con `{email}` y contraseña.
- `config.error`: `invalid_auth`, `cannot_connect`.
- `config.abort`: `already_configured`, `reauth_successful`,
  `reauth_entry_not_found`.

Un test comprueba que los tres ficheros tienen exactamente las mismas claves,
para que no se desincronicen.

## Pruebas

- `api`: 401 tras renovar y 401/403 en el login lanzan `EliteAuthError`; 429 no.
- Coordinadores: `EliteAuthError` se traduce en `ConfigEntryAuthFailed`.
- Config flow: el flujo de reautenticación guarda la contraseña nueva y recarga;
  credenciales incorrectas muestran `invalid_auth`; error de red muestra
  `cannot_connect`.
- Traducciones: JSON válido y mismas claves en los tres ficheros.

## Documentación

Al terminar hay que actualizar el sitio de documentación
(`EdificioElite/docs`): `instalacion.md` (ya no hay que borrar y volver a
añadir), `troubleshooting.md`, `index.md` y `funcionamiento.md`.
