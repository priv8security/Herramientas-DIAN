# Herramientas DIAN

Suite **Herramientas DIAN** para **Windows**. Incluye **Consulta terceros**: consulta terceros en la **DIAN** (Colombia), guarda resultados en **SQLite** e integra **Excel** con macros VBA.

## Uso rápido

1. En un equipo nuevo: crea la carpeta **`Herramientas DIAN`**, copia solo **`Install.bat`**, configura la URL al inicio del `.bat` y dale **doble clic**.
2. Ejecuta **`Check.bat`** (Python, pip, `.env` y comprobaciones).
3. Ejecuta **`ConsultaTerceros.bat`** e instala la macro en Excel desde el menú.

### Primera instalación (`Install.bat`)

1. Crea una carpeta, por ejemplo `C:\Herramientas DIAN`.
2. Copia ahí **solo** `Install.bat` (también va en el repo tras clonar).
3. La base del repo en `Install.bat` debe apuntar a tu rama publicada (por defecto `main`):

   ```bat
   set "DIAN_RAW_BASE=https://raw.githubusercontent.com/priv8security/Herramientas-DIAN/refs/heads/main"
   ```

4. **Doble clic** en `Install.bat`: deja en la carpeta **solo** `Install.bat` (borra todo lo demás), descarga `Install.ps1` en la raíz, lo ejecuta (Bypass / permisos). `Install.ps1` instala Git si falta (**UAC**), clona el repo y **elimina** `Install.bat` e `Install.ps1` de arranque; `Install.bat` no toca el resto del proyecto salvo esa limpieza inicial.
5. **`Check.bat`** y **`ConsultaTerceros.bat`**.

La base `App\DB\TercerosDIAN.db` no viene del repo. Reinstalar conserva `.env` y la base local.

### Estructura del proyecto

| Carpeta | Uso |
|---------|-----|
| `App/` | Python (`ConsultaTerceros.py`, `actualizacion.py`, …), `VBS/`, `DB/` |
| `App/PS/` | Scripts PowerShell y `asegurar_*.cmd` |
| `App/VBS/` | Launcher `.vbs` y macro `consultar_tercero.bas` |
| `App/DB/` | SQLite `TercerosDIAN.db` |
| `Log/`, `BK/` | Logs y respaldos Excel |

**Desarrolladores:** `git clone` y omitir `Install.bat`.

### Actualizaciones (todo menos la base de datos)

En cada cliente:

1. Al publicar con **`Publicar-Main.bat`** (o el flujo de desarrollo equivalente) se sube `CheckForUpdates.txt` con `UPDATE|vX.Y.Z` (versión automática).
2. Al abrir **`ConsultaTerceros.bat`**, el programa hace `git fetch` y muestra **«Nueva versión disponible»**; el usuario elige si descarga desde GitHub.

Se sincroniza el repo con git. **No se sustituye**:

| Archivo | Motivo |
|---------|--------|
| `App/DB/TercerosDIAN.db` | Datos de terceros de ese PC (ignorado en git + respaldo antes de cada `git reset`) |
| `.env` | Rutas y URLs locales |
| `Log/`, `BK/` | Generados en uso |

El resto del código y archivos de configuración de ejemplo sí se actualizan.

### `Check.bat` (entorno Python / pip / Git)

**No descarga el código del programa** (eso es `Install.bat`). `Check.bat` hace:

1. Verifica archivos del proyecto y `.env`
2. `App/PS/AsegurarEntorno.ps1` (Python 3.10+, `requests`, `pywin32`, `tkinter`)
3. `App/PS/AsegurarGit.ps1` (Git for Windows; UAC si falta)
4. Alinea `DIAN_CARPETA_APP` en `.env`
5. Caché opcional en `App/PS/CacheInstaladores/` (Git si falta; wheels pip si faltan librerías). Python se instala en el paso 2, no se guarda en caché.

Las **actualizaciones de versión** se aplican al abrir `ConsultaTerceros.bat` (señal `CheckForUpdates.txt` + git), no en `Check.bat`.

## Requisitos

Windows **8 o posterior**, Python 3.10+, Microsoft Excel (para macros), dependencias en `requirements.txt`.

### Compatibilidad de instaladores (`.bat` / `.ps1`)

Los lanzadores usan **solo herramientas de Windows**, sin winget ni PowerShell 7:

| Función | Implementación |
|---------|----------------|
| Ejecutar scripts | `WindowsPowerShell\v1.0\powershell.exe` con `-ExecutionPolicy Bypass` |
| Descargar archivos | `certutil -urlcache -split -f` → si falla, `System.Net.WebClient` + TLS |
| Unicode en consola | `%SystemRoot%\System32\chcp.com` 65001 |
| Menú sin consola | `%SystemRoot%\System32\wscript.exe` |

La lógica compartida está en `App/PS/UtilidadesNativas.ps1`.

## Actualizaciones automáticas

En `.env`:

| Variable | Uso |
|----------|-----|
| `DIAN_GIT_REPO_URL` | Repo HTTPS para clonar y actualizar (`https://github.com/priv8security/Herramientas-DIAN.git`). |
| `DIAN_GIT_BRANCH` | Rama a sincronizar (por defecto `main`). |

### Señal en el repo (`CheckForUpdates.txt`)

El cliente hace **`git fetch`** y lee `CheckForUpdates.txt` del commit remoto (`git show FETCH_HEAD:CheckForUpdates.txt`). Solo si la señal es `UPDATE|v1.0.1` (u otra versión) y hay commits nuevos, sincroniza el proyecto:

1. `git fetch --depth 1 origin <rama>`
2. `git checkout -B <rama> FETCH_HEAD` y `git reset --hard <rama>`

Así se actualizan **todos** los archivos versionados del repo (README, `ReemplazarCaracteresEspeciales.txt`, etc.).

El repo incluye **`.env`**, **`App/DB/TercerosDIAN.db`** y rutas en **`App/PS/asegurar_*.cmd`** para que un `clone` o actualización por git traiga el proyecto completo. En cada PC solo se conserva localmente tu **`CheckForUpdates.txt`** (preferencia `SI` / versión instalada). En `.gitignore` quedan solo `__pycache__` y `App/PS/CacheInstaladores/`.

- **`UPDATE|v*`** — hay versión publicada; si el commit local difiere del remoto, se sincroniza.
- **`OK|v1.0.0`** — no se ofrece actualización por este canal.

Al publicar (desarrollador):

1. Deja el mensaje de commit en `git-commit-msg.txt` (o déjalo vacío: se genera uno al publicar la señal).
2. Ejecuta **`Publicar-Main.bat`**: incrementa el parche en `UPDATE|v*`, commit (incluye la señal), `git push` y restaura tu `CheckForUpdates.txt` local.

```powershell
# O manualmente, sin Publicar-Main.bat:
# CheckForUpdates.txt en el repo → UPDATE|v1.0.1
git add -A
git commit -m "Versión 1.0.1"
git push origin main
```

### Preferencias locales (opcional en cada PC)

Crea `CheckForUpdates.txt` en la carpeta del proyecto (o deja que el programa lo actualice solo):

```text
SI
v1.0.0
```

- **`SI`** — instalar sin preguntar cuando git detecte `UPDATE|v*` en origin.
- Segunda línea — versión instalada en ese equipo (se actualiza sola tras descargar).

## Código Python por tema (`App/dian/`)

| Archivo | Tema |
|---------|------|
| `config_env.py` | Lectura/escritura `.env` (consulta + git) |
| `consola.py` | Colores y mensajes en terminal |
| `actualizacion_git.py` | `git fetch`, `CheckForUpdates.txt`, sincronizar repo |

`ConsultaTerceros.py` y `actualizacion.py` son **entradas**; la lógica repetida vive en `dian/`.

PowerShell: `_Rutas.ps1` (carpetas), `_ConfigEntorno.ps1` (versiones Python/Git), `UtilidadesNativas.ps1` (descargas).

## Mantener el proyecto limpio

Este repositorio es **autónomo** (no comparte código con otros proyectos de `htdocs`).

| Generado al usar / instalar | Dónde | En git |
|-----------------------------|--------|--------|
| Logs | `Log/*.log` | Sí (si existen) |
| Respaldos Excel | `BK/` | Sí (si existen) |
| Base SQLite | `App/DB/TercerosDIAN.db` | Sí |
| Rutas Python/Git | `App/PS/asegurar_entorno.cmd`, `App/PS/asegurar_git.cmd` | No (generados en Check/Install; `.gitignore`) |
| Caché offline | `App/PS/CacheInstaladores/` | No (`.gitignore`) |
| Bytecode Python | `App/__pycache__/` | No (`.gitignore`) |

## Aviso

Proyecto no afiliado a la DIAN. Uso responsable según sus políticas y la ley de datos.
