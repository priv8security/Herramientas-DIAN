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

4. **Doble clic** en `Install.bat` (solo en carpeta vacía o dedicada): descarga `Install.ps1`, repara UTF-8/BOM si hace falta y ejecuta la instalación. **No** borra carpetas ni archivos sueltos del usuario (no uses `rd /s`). Si el programa ya está instalado, `Install.bat` **no hace nada** salvo que ejecutes `Install.bat REINSTALAR`. Al terminar, quita `Install.bat` e `Install.ps1` de arranque en la raíz.
5. **`Check.bat`** y **`ConsultaTerceros.bat`**.

La **primera** descarga incluye `App\DB\TercerosDIAN.db` del repo; en **actualizaciones** solo se conserva la copia local de ese archivo.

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

1. Al publicar con **`Publicar-Main.bat`** se sube `CheckForUpdates.txt` con solo la versión (`vX.Y.Z`; el parche sube automático).
2. Al abrir **`ConsultaTerceros.bat`**, el programa hace `git fetch` y, si **origin tiene commits distintos** a tu copia (`HEAD` ≠ `FETCH_HEAD`), ofrece sincronizar; el usuario elige si descarga desde GitHub.

Se sincroniza el repo con git. **No se sustituye**:

| Archivo | Motivo |
|---------|--------|
| `App/DB/TercerosDIAN.db` | Datos de terceros de ese PC |
| `Log/`, `BK/` | Generados en uso |

El resto del código y archivos de configuración de ejemplo sí se actualizan.

### `Check.bat` (entorno Python / pip / Git)

**No descarga el código del programa** (eso es `Install.bat`). `Check.bat` hace:

1. Verifica archivos del proyecto y `.env`
2. `App/PS/AsegurarEntorno.ps1` (Python 3.10+, `requests`, `pywin32`, `tkinter`)
3. `App/PS/AsegurarGit.ps1` (Git for Windows; UAC si falta)
4. Alinea `DIAN_CARPETA_APP` en `.env`
5. Caché opcional en `App/PS/CacheInstaladores/` (Git si falta; wheels pip si faltan librerías). Python se instala en el paso 2, no se guarda en caché.
6. **Font Awesome** (`fa-solid-900.ttf`) en `App/fonts/` y registro en el perfil de Windows (iconos de la ventana; ver `App/PS/Instalar-FuentesGui.ps1`). `Install.bat` lo ejecuta tras clonar el repo.

Las **actualizaciones del código** se ofrecen al abrir `ConsultaTerceros.bat` (comparación git con origin), no en `Check.bat`.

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
| `DIAN_MENSAJE_DONACION_URL` | (Opcional) URL de un `.txt` o HTML simple para la franja superior de donación en la GUI. Líneas con `#` se ignoran. |

### Detección de cambios (git + `CheckForUpdates.txt` opcional)

El cliente hace **`git fetch`** y compara el commit local con `FETCH_HEAD`. Si hay **cambios en origin**, ofrece descargar. `CheckForUpdates.txt` en el remoto solo **informa la versión** en el mensaje (`vX.Y.Z`); no hace falta subir ese archivo para que un `git push` de código se detecte:

1. `git fetch --depth 1 origin <rama>`
2. `git checkout -B <rama> FETCH_HEAD` y `git reset --hard <rama>`

Así se actualizan **todos** los archivos versionados del repo (README, `ReemplazarCaracteresEspeciales.txt`, etc.).

El repo incluye **todo** (`.env`, `App/DB/TercerosDIAN.db`, `CheckForUpdates.txt`, etc.) para que la **primera** descarga (`Install.bat` / `--instalar-inicial`) sea completa. En **actualizaciones** (`ConsultaTerceros.bat`) el `git reset` sustituye todos los archivos versionados **excepto** `App/DB/TercerosDIAN.db` local. En `.gitignore` quedan solo `__pycache__`, `App/PS/CacheInstaladores/` y los `asegurar_*.cmd` generados en cada PC.

En **GitHub**, conviene mantener `CheckForUpdates.txt` con `vX.Y.Z` (Publicar-Main.bat lo sube al publicar) para que el diálogo muestre la versión; la decisión de actualizar depende del **commit remoto**, no solo de ese archivo.

Al publicar (desarrollador):

1. Deja el mensaje de commit en `git-commit-msg.txt` (o déjalo vacío: se genera uno al publicar).
2. Ejecuta **`Publicar-Main.bat`**: incrementa `vX.Y.Z` en `CheckForUpdates.txt`, commit, `git push` y restaura tu copia local (`SI` / versión instalada).

```powershell
# O manualmente:
# CheckForUpdates.txt en el repo → v1.0.1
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

- **`SI`** — instalar sin preguntar cuando la versión en origin sea distinta a la instalada.
- Segunda línea — versión instalada en ese equipo (se actualiza sola tras descargar).

## Código Python por tema (`App/dian/`)

| Archivo | Tema |
|---------|------|
| `config_env.py` | Lectura/escritura `.env` (consulta + git) |
| `consola.py` | Colores y mensajes en terminal |
| `actualizacion_git.py` | `git fetch`, comparar commits, sincronizar repo |

`ConsultaTerceros.py` y `actualizacion.py` son **entradas**; la lógica repetida vive en `dian/`.

PowerShell: `_Rutas.ps1` (carpetas), `_ConfigEntorno.ps1` (versiones Python/Git), `UtilidadesNativas.ps1` (descargas).

## Mantener el proyecto limpio

Este repositorio es **autónomo** (no comparte código con otros proyectos de `htdocs`).

| Generado al usar / instalar | Dónde | En git |
|-----------------------------|--------|--------|
| Logs | `Log/*.log` | No (`.gitignore`) |
| Respaldos Excel | `BK/` (salvo `.gitkeep`) | No (`.gitignore`) |
| Base SQLite | `App/DB/TercerosDIAN.db` | Sí |
| Rutas Python/Git | `App/PS/asegurar_entorno.cmd`, `App/PS/asegurar_git.cmd` | No (generados en Check/Install; `.gitignore`) |
| Caché offline | `App/PS/CacheInstaladores/` | No (`.gitignore`) |
| Bytecode Python | `App/__pycache__/` | No (`.gitignore`) |

## Aviso

Proyecto no afiliado a la DIAN. Uso responsable según sus políticas y la ley de datos.
