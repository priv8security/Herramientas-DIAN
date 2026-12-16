import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from dian.config_env import ConfigEnv

oClaveRepoUrl = ConfigEnv.CLAVE_REPO_URL
oClaveGitBranch = ConfigEnv.CLAVE_GIT_BRANCH
oNombreCmdGit = "asegurar_git.cmd"
oRutaDbTerceros = "App/DB/TercerosDIAN.db"
oArchivosSoloDesarrollo = ("Publicar-Main.bat",)
oNombreEstadoLocal = "version_local.json"
oNombreArchivoActualizaciones = "CheckForUpdates.txt"
oPrefijoComandoUpdate = "UPDATE"
oPrefijoComandoOk = "OK"

# Función para quitar archivos del repo que no deben quedar en instalaciones cliente

def EliminarArchivosSoloDesarrollo(pRaiz):
    oRaiz = Path(pRaiz).resolve()
    for oNombre in oArchivosSoloDesarrollo:
        oRuta = oRaiz / oNombre
        if oRuta.is_file():
            try:
                oRuta.unlink()
            except OSError:
                pass

# Función para la carpeta App/PS (scripts PowerShell y .cmd del instalador)

def DirectorioPs(pDirectorioRaiz):
    return Path(pDirectorioRaiz).resolve() / "App" / "PS"

# Función para separador de ruta según el sistema operativo

def os_sep():
    return "\\" if sys.platform == "win32" else "/"

# Función para cargar estado de la última versión aplicada

def CargarEstadoLocal(pDirectorioApp):
    oRuta = pDirectorioApp / oNombreEstadoLocal
    if not oRuta.is_file():
        return {}
    try:
        return json.loads(oRuta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}

# Función para guardar el estado tras una actualización correcta

def GuardarEstadoLocal(pDirectorioApp, pVersion="", pCommit=""):
    oRuta = pDirectorioApp / oNombreEstadoLocal
    oDatos = {
        "version": (pVersion or "").strip(),
        "commit": (pCommit or "").strip(),
    }
    oRuta.write_text(json.dumps(oDatos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

# Función para quitar el prefijo «v» de una etiqueta de versión

def _VersionSinPrefijo(pTexto):
    oTexto = (pTexto or "").strip()
    if oTexto.lower().startswith("v"):
        return oTexto[1:].strip()
    return oTexto

# Función para convertir una versión en tupla comparable (1.0.2 → (1, 0, 2))

def NormalizarVersion(pTexto):
    oLimpio = _VersionSinPrefijo(pTexto)
    if not oLimpio:
        return ()
    oPartes = []
    for oSegmento in oLimpio.split("."):
        oSegmento = oSegmento.strip()
        if oSegmento.isdigit():
            oPartes.append(int(oSegmento))
        else:
            break
    return tuple(oPartes)

# Función para parsear una línea clickonce «COMANDO|vversión»

def ParsearLineaClickOnce(pLinea):
    oLinea = (pLinea or "").strip()
    if not oLinea or oLinea.startswith("#"):
        return None, None
    if "|" not in oLinea:
        return None, None
    oComando, oVersion = oLinea.split("|", 1)
    oComando = oComando.strip().upper()
    oVersion = _VersionSinPrefijo(oVersion.strip())
    if not oComando:
        return None, None
    return oComando, oVersion or None

# Función para leer el primer comando|versión válido de un texto clickonce

def ParsearTextoClickOnce(pTexto):
    for oLinea in (pTexto or "").splitlines():
        oComando, oVersion = ParsearLineaClickOnce(oLinea)
        if oComando:
            return oComando, oVersion
    return None, None

# Función para leer un archivo del árbol que acaba de traer git fetch (sin HTTP)

def LeerTextoArchivoEnGit(pGit, pRaiz, pRevision, pRutaEnRepo):
    oCode, oTexto, _ = EjecutarGit(pGit, ["show", f"{pRevision}:{pRutaEnRepo}"], pRaiz)
    if oCode != 0:
        return None
    return oTexto

def _QuitarBomTexto(pTexto):
    if not pTexto:
        return pTexto
    return pTexto.lstrip("\ufeff")

def _VersionDesdeLineaSimple(pLinea):
    oLinea = _QuitarBomTexto((pLinea or "").strip())
    if not oLinea:
        return None
    if oLinea.lower().startswith("v"):
        return _VersionSinPrefijo(oLinea)
    if all(oCar.isdigit() or oCar == "." for oCar in oLinea):
        return oLinea
    return None

def LeerVersionPublicadaRemota(pTexto):
    """Versión publicada en GitHub: v1.0.1 (o legacy UPDATE|v1.0.1)."""
    pTexto = _QuitarBomTexto(pTexto or "")
    oComando, oVersion = ParsearTextoClickOnce(pTexto)
    if oComando == oPrefijoComandoUpdate and oVersion:
        return oVersion
    if oComando == oPrefijoComandoOk:
        return None
    for oLinea in (pTexto or "").splitlines():
        oLinea = _QuitarBomTexto(oLinea.strip())
        if not oLinea or oLinea.startswith("#"):
            continue
        oMayus = oLinea.upper()
        if oMayus == "SI" or oMayus.startswith("SI "):
            continue
        oCmd, oVer = ParsearLineaClickOnce(oLinea)
        if oCmd == oPrefijoComandoUpdate and oVer:
            return oVer
        if oCmd == oPrefijoComandoOk:
            continue
        oDesdeLinea = _VersionDesdeLineaSimple(oLinea)
        if oDesdeLinea:
            return oDesdeLinea
    return None

def LeerSenalActualizacionRemota(pTexto):
    oVersion = LeerVersionPublicadaRemota(pTexto)
    if oVersion:
        return True, oVersion
    return False, None

# Función para la ruta del archivo local CheckForUpdates.txt

def RutaArchivoActualizacionesLocal(pDirectorioRaiz):
    return Path(pDirectorioRaiz).resolve() / oNombreArchivoActualizaciones

# Función para leer CheckForUpdates.txt local (SI = instalar sin preguntar; versión instalada)

def LeerConfigClickOnce(pDirectorioRaiz):
    oRuta = RutaArchivoActualizacionesLocal(pDirectorioRaiz)
    if not oRuta.is_file():
        return False, None
    try:
        oTexto = oRuta.read_text(encoding="utf-8")
    except OSError:
        return False, None
    oLineas = [oLinea.strip() for oLinea in oTexto.splitlines() if oLinea.strip() and not oLinea.startswith("#")]
    if not oLineas:
        return False, None

    oAuto = False
    oVersion = None
    for oLinea in oLineas:
        oComando, oVer = ParsearLineaClickOnce(oLinea)
        if oComando in (oPrefijoComandoUpdate, oPrefijoComandoOk) and oVer:
            oVersion = oVer
            continue
        oMayus = oLinea.upper()
        if oMayus == "SI" or oMayus.startswith("SI "):
            oAuto = True
            if oMayus.startswith("SI ") and len(oLinea.split(None, 1)) > 1:
                oVersion = _VersionSinPrefijo(oLinea.split(None, 1)[1].strip())
        elif not oVersion and oLinea.lower().startswith("v"):
            oVersion = _VersionSinPrefijo(oLinea)
        elif not oVersion and all(oCar.isdigit() or oCar == "." for oCar in oLinea):
            oVersion = oLinea

    return oAuto, oVersion or None

# Función para leer la versión instalada (local clickonce o version_local.json)

def VersionInstaladaLocal(pDirectorioRaiz, pDirectorioApp):
    _, oVersionClick = LeerConfigClickOnce(pDirectorioRaiz)
    if oVersionClick:
        return oVersionClick
    oEstado = CargarEstadoLocal(pDirectorioApp)
    oDesdeEstado = (oEstado.get("version") or "").strip()
    if oDesdeEstado:
        return _VersionSinPrefijo(oDesdeEstado)
    return None

# Función para guardar en CheckForUpdates.txt local la versión tras actualizar (conserva SI si existía)

def GuardarVersionClickOnce(pDirectorioRaiz, pVersion):
    oRuta = RutaArchivoActualizacionesLocal(pDirectorioRaiz)
    oAuto, _ = LeerConfigClickOnce(pDirectorioRaiz)
    oVer = _VersionSinPrefijo(pVersion)
    if not oVer:
        return
    if oAuto:
        oTexto = f"SI\nv{oVer}\n"
    else:
        oTexto = f"v{oVer}\n"
    try:
        oRuta.write_text(oTexto, encoding="utf-8")
    except OSError:
        pass

# Función para preguntar actualización en consola

def PreguntarConsola(pTexto):
    oR = input(f"{pTexto} (s/n): ").strip().lower()
    return oR in ("s", "si", "sí", "y", "yes")

# Función para preguntar actualización con ventana (si hay tkinter)

def PreguntarVentana(pTexto, pTitulo="Actualización disponible", pParent=None):
    try:
        import tkinter as tk
        from tkinter import messagebox

        if pParent is not None:
            try:
                pParent.attributes("-topmost", True)
                pParent.lift()
                pParent.update_idletasks()
                oSi = messagebox.askyesno(pTitulo, pTexto, parent=pParent)
                return oSi
            finally:
                try:
                    pParent.attributes("-topmost", False)
                except tk.TclError:
                    pass
        oRaiz = tk.Tk()
        oRaiz.withdraw()
        oRaiz.attributes("-topmost", True)
        oSi = messagebox.askyesno(pTitulo, pTexto)
        oRaiz.destroy()
        return oSi
    except Exception:
        return PreguntarConsola(pTexto)

# Función para localizar git.exe (asegurar_git.cmd o PATH)

def ResolverGitExe(pDirectorioRaiz):
    oCmd = DirectorioPs(pDirectorioRaiz) / oNombreCmdGit
    if oCmd.is_file():
        try:
            for oLinea in oCmd.read_text(encoding="utf-8", errors="ignore").splitlines():
                oLinea = oLinea.strip()
                if oLinea.upper().startswith("SET ") and "DIAN_GIT=" in oLinea.upper():
                    oValor = oLinea.split("=", 1)[1].strip().strip('"')
                    if oValor and Path(oValor).is_file():
                        return oValor
        except OSError:
            pass
    oDesdePath = shutil.which("git")
    return oDesdePath

# Función para ejecutar git y devolver (código, stdout, stderr)

def EjecutarGit(pEjecutable, pArgumentos, pDirectorio, pTimeout=180):
    oComando = [pEjecutable, *pArgumentos]
    oFlags = {}
    if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW"):
        oFlags["creationflags"] = subprocess.CREATE_NO_WINDOW
    oProc = subprocess.run(
        oComando,
        cwd=str(pDirectorio),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=pTimeout,
        **oFlags,
    )
    return oProc.returncode, (oProc.stdout or "").strip(), (oProc.stderr or "").strip()

# Función para leer repo HTTPS y rama desde .env

def RepoYBranchDesdeConfig(pEnv):
    oRepo = (pEnv.get(oClaveRepoUrl) or "").strip().rstrip("/")
    oBranch = (pEnv.get(oClaveGitBranch) or "").strip() or "main"
    return oRepo, oBranch

# Función para asegurar remote origin apuntando al repo publicado

def AsegurarRemoteGit(pGit, pRaiz, pRepoUrl):
    oCode, oUrl, _ = EjecutarGit(pGit, ["remote", "get-url", "origin"], pRaiz)
    if oCode != 0:
        return EjecutarGit(pGit, ["remote", "add", "origin", pRepoUrl], pRaiz)[0]
    if oUrl.rstrip("/").lower() != pRepoUrl.rstrip("/").lower():
        return EjecutarGit(pGit, ["remote", "set-url", "origin", pRepoUrl], pRaiz)[0]
    return 0

# Función para copiar a temporal preferencias locales antes de git reset

def RespaldarArchivosCliente(pRaiz, pEsActualizacion=False):
    if not pEsActualizacion:
        return {}
    oRespaldos = {}
    for oRel in (oRutaDbTerceros,):
        oRuta = pRaiz / oRel.replace("/", os_sep())
        if not oRuta.is_file():
            continue
        with tempfile.NamedTemporaryFile(delete=False, suffix=oRuta.suffix or ".bak") as oTmp:
            oRutaTmp = Path(oTmp.name)
        shutil.copy2(oRuta, oRutaTmp)
        oRespaldos[oRel] = oRutaTmp
    return oRespaldos

# Función para devolver al disco los respaldos tras un git reset

def RestaurarArchivosCliente(pRaiz, pRespaldos):
    for oRel, oTemporal in pRespaldos.items():
        if not oTemporal.is_file():
            continue
        oDestino = pRaiz / oRel.replace("/", os_sep())
        oDestino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(oTemporal, oDestino)
        try:
            oTemporal.unlink()
        except OSError:
            pass

# Función para mover logs locales no versionados que impedirían git checkout

def LiberarArchivosGeneradosQueBloqueanCheckout(pRaiz, pGit, pRef="FETCH_HEAD"):
    oCode, oLista, _ = EjecutarGit(pGit, ["ls-tree", "-r", "--name-only", pRef], pRaiz)
    if oCode != 0 or not oLista:
        return
    oRaiz = Path(pRaiz).resolve()
    for oRel in oLista.splitlines():
        oRel = oRel.strip()
        if not oRel or not (oRel.startswith("Log/") and oRel.endswith(".log")):
            continue
        oCodeIdx, _, _ = EjecutarGit(pGit, ["ls-files", "--error-unmatch", oRel], pRaiz)
        if oCodeIdx == 0:
            continue
        oRuta = oRaiz / oRel.replace("/", os_sep())
        if not oRuta.is_file():
            continue
        oRespaldo = oRuta.with_name(oRuta.name + ".pre-actualizacion.bak")
        try:
            if oRespaldo.is_file():
                oRespaldo.unlink()
            oRuta.replace(oRespaldo)
        except OSError:
            try:
                oRuta.unlink()
            except OSError:
                pass

# Función para git fetch y comparar HEAD con el remoto

def EjecutarFetchRemoto(pRaiz, pRepoUrl, pBranch, pGit):
    if not pGit:
        raise RuntimeError("Git no está instalado ni configurado (ejecuta Check.bat).")

    pRaiz = Path(pRaiz).resolve()
    if not (pRaiz / ".git").is_dir():
        oCode, _, oErr = EjecutarGit(pGit, ["init"], pRaiz)
        if oCode != 0:
            raise RuntimeError(oErr or "git init falló")

    oCode = AsegurarRemoteGit(pGit, pRaiz, pRepoUrl)
    if oCode != 0:
        raise RuntimeError("No se pudo configurar git remote origin")

    oCode, _, oErr = EjecutarGit(
        pGit,
        ["fetch", "--depth", "1", "origin", pBranch],
        pRaiz,
    )
    if oCode != 0:
        raise RuntimeError(oErr or f"git fetch origin {pBranch} falló")

    oCode, oFetch, _ = EjecutarGit(pGit, ["rev-parse", "FETCH_HEAD"], pRaiz)
    if oCode != 0 or not oFetch:
        raise RuntimeError("No se pudo leer FETCH_HEAD tras fetch")

    oCode, oHead, _ = EjecutarGit(pGit, ["rev-parse", "HEAD"], pRaiz)
    oHead = oHead if oCode == 0 else ""

    return {
        "cambio": oHead != oFetch,
        "commit": oFetch,
        "head": oHead,
    }

# Función para alinear el árbol de trabajo con el remoto (en actualización conserva solo TercerosDIAN.db)

def SincronizarConGit(pRaiz, pRepoUrl, pBranch, pGit, pAplicarCambios, pEsActualizacion=False):
    oFetchInfo = EjecutarFetchRemoto(pRaiz, pRepoUrl, pBranch, pGit)
    oFetch = oFetchInfo["commit"]

    if not oFetchInfo["cambio"]:
        return {"cambio": False, "commit": oFetch}

    if not pAplicarCambios:
        return {"cambio": True, "commit": oFetch}

    pRaiz = Path(pRaiz).resolve()

    oRespaldos = RespaldarArchivosCliente(pRaiz, pEsActualizacion=pEsActualizacion)
    try:
        if pEsActualizacion:
            LiberarArchivosGeneradosQueBloqueanCheckout(pRaiz, pGit)
        oCode, _, oErr = EjecutarGit(pGit, ["checkout", "-B", pBranch, "FETCH_HEAD"], pRaiz)
        if oCode != 0:
            raise RuntimeError(oErr or "git checkout falló")
        oCode, _, oErr = EjecutarGit(pGit, ["reset", "--hard", pBranch], pRaiz)
        if oCode != 0:
            raise RuntimeError(oErr or "git reset --hard falló")
    finally:
        RestaurarArchivosCliente(pRaiz, oRespaldos)

    EliminarArchivosSoloDesarrollo(pRaiz)

    oCode, oCommit, _ = EjecutarGit(pGit, ["rev-parse", "HEAD"], pRaiz)
    if oCode != 0:
        oCommit = oFetch
    return {"cambio": True, "commit": oCommit}

# Función para la primera descarga (o alinear carpeta sin .git) sin exigir UPDATE| en CheckForUpdates.txt

def InstalarDesdeGitRemoto(
    pDirectorioRaiz,
    pUsarVentana=False,
    pForzarPregunta=False,
):
    pDirectorioRaiz = Path(pDirectorioRaiz).resolve()
    oDirectorioPs = DirectorioPs(pDirectorioRaiz)
    oEnv = ConfigEnv.leer_raiz(pDirectorioRaiz)
    oRepoUrl, oBranch = RepoYBranchDesdeConfig(oEnv)
    if not oRepoUrl:
        return {"actualizado": False, "motivo": "sin_url_repo"}

    oGit = ResolverGitExe(pDirectorioRaiz)
    if not oGit:
        return {"actualizado": False, "motivo": "sin_git"}

    try:
        oPrevio = SincronizarConGit(
            pDirectorioRaiz,
            oRepoUrl,
            oBranch,
            oGit,
            pAplicarCambios=False,
            pEsActualizacion=False,
        )
    except Exception as oError:
        return {"actualizado": False, "motivo": "error_git", "error": str(oError)}

    if not oPrevio.get("cambio"):
        return {
            "actualizado": False,
            "motivo": "al_dia",
            "commit": oPrevio.get("commit"),
            "instalacion": True,
        }

    oMensaje = (
        f"Se descargará la versión actual del programa desde git (origin/{oBranch}).\n\n"
        "Se descargará todo lo publicado en el repo (incluye .env y base SQLite del remoto).\n\n"
        "¿Continuar?"
    )
    if pForzarPregunta:
        oPreguntar = PreguntarVentana if pUsarVentana else PreguntarConsola
        if not oPreguntar(oMensaje):
            return {"actualizado": False, "motivo": "cancelado", "instalacion": True}

    try:
        oSync = SincronizarConGit(
            pDirectorioRaiz,
            oRepoUrl,
            oBranch,
            oGit,
            pAplicarCambios=True,
            pEsActualizacion=False,
        )
    except Exception as oError:
        return {
            "actualizado": False,
            "motivo": "error_git",
            "error": str(oError),
            "instalacion": True,
        }

    GuardarEstadoLocal(oDirectorioPs, pCommit=oSync.get("commit", ""))
    return {
        "actualizado": bool(oSync.get("cambio")),
        "motivo": "instalacion_git" if oSync.get("cambio") else "al_dia",
        "commit": oSync.get("commit"),
        "instalacion": True,
    }

def _VersionPublicadaDesdeFetch(pGit, pRaiz):
    oTexto = LeerTextoArchivoEnGit(
        pGit,
        pRaiz,
        "FETCH_HEAD",
        oNombreArchivoActualizaciones,
    )
    if not oTexto:
        return None
    return LeerVersionPublicadaRemota(oTexto)

def _TextoDetalleCambioRemoto(pFetchInfo, pVersionPublicada, pVersionLocal):
    oHead = (pFetchInfo.get("head") or "").strip()
    oFetch = (pFetchInfo.get("commit") or "").strip()
    oLineas = []
    if pVersionPublicada:
        oLineas.append(f"Versión en GitHub: v{pVersionPublicada}")
    if pVersionLocal and pVersionPublicada and pVersionLocal != pVersionPublicada:
        oLineas.append(f"Versión en este equipo: v{pVersionLocal}")
    if oHead and oFetch:
        oLineas.append(f"Commit local: {oHead[:12]}")
        oLineas.append(f"Commit en origin: {oFetch[:12]}")
    elif oFetch:
        oLineas.append(f"Commit en origin: {oFetch[:12]}")
    if not oLineas:
        oLineas.append("Hay cambios nuevos en el repositorio remoto.")
    return "\n".join(oLineas)

# Función principal: git fetch; si HEAD ≠ FETCH_HEAD ofrece sincronizar (versión es solo informativa)

def VerificarYActualizarSiAplica(
    pDirectorioRaiz,
    pUsarVentana=False,
    pForzarPregunta=True,
    pVentanaPadre=None,
):
    pDirectorioRaiz = Path(pDirectorioRaiz).resolve()
    oDirectorioPs = DirectorioPs(pDirectorioRaiz)
    oEnv = ConfigEnv.leer_raiz(pDirectorioRaiz)
    oRepoUrl, oBranch = RepoYBranchDesdeConfig(oEnv)
    oAutoActualizar, _ = LeerConfigClickOnce(pDirectorioRaiz)
    # SI en CheckForUpdates solo auto-actualiza en consola; en GUI siempre preguntar
    # (git reset --hard molesta ventanas del Explorador abiertas en la carpeta del proyecto).
    if oAutoActualizar and pForzarPregunta and not pUsarVentana:
        pForzarPregunta = False

    if not oRepoUrl:
        return {"actualizado": False, "motivo": "sin_url_repo"}

    oGit = ResolverGitExe(pDirectorioRaiz)
    if not oGit:
        return {"actualizado": False, "motivo": "sin_git"}

    try:
        oPrevio = EjecutarFetchRemoto(pDirectorioRaiz, oRepoUrl, oBranch, oGit)
    except Exception as oError:
        return {"actualizado": False, "motivo": "error_git", "error": str(oError)}

    oVersionPublicada = _VersionPublicadaDesdeFetch(oGit, pDirectorioRaiz)
    oVersionLocal = VersionInstaladaLocal(pDirectorioRaiz, oDirectorioPs)

    if not oPrevio.get("cambio"):
        if oVersionPublicada:
            GuardarVersionClickOnce(pDirectorioRaiz, oVersionPublicada)
            GuardarEstadoLocal(
                oDirectorioPs,
                pVersion=oVersionPublicada,
                pCommit=oPrevio.get("commit") or "",
            )
        return {
            "actualizado": False,
            "motivo": "al_dia",
            "version": oVersionPublicada or oVersionLocal,
            "auto_actualizar": oAutoActualizar,
            "commit": oPrevio.get("commit"),
        }

    oTuplaLocal = NormalizarVersion(oVersionLocal or "")
    oTuplaPublicada = NormalizarVersion(oVersionPublicada or "")
    if oTuplaLocal and oTuplaPublicada and oTuplaLocal > oTuplaPublicada:
        return {
            "actualizado": False,
            "motivo": "al_dia",
            "version": oVersionLocal,
            "auto_actualizar": oAutoActualizar,
            "commit": oPrevio.get("head"),
        }

    oEtiqueta = (
        f"v{oVersionPublicada}"
        if oVersionPublicada
        else "nuevos commits"
    )
    oDetalleVersion = _TextoDetalleCambioRemoto(oPrevio, oVersionPublicada, oVersionLocal)
    oLineaLocal = (
        f"Versión en este equipo: v{oVersionLocal}"
        if oVersionLocal
        else "Versión en este equipo: (desconocida)"
    )
    oLineaNueva = (
        f"Versión disponible en GitHub: v{oVersionPublicada}"
        if oVersionPublicada
        else f"Hay una actualización en GitHub ({oEtiqueta})."
    )
    oMensaje = (
        f"{oLineaLocal}\n{oLineaNueva}\n\n"
        f"{oDetalleVersion}\n\n"
        "¿Descargar e instalar ahora?\n"
        f"Si eliges No, se abrirá la aplicación con la versión actual de este equipo.\n\n"
        f"Se sincronizará el proyecto con origin/{oBranch}.\n"
        "Se actualizará todo desde GitHub excepto tu base local App/DB/TercerosDIAN.db."
    )
    if pForzarPregunta:
        oTitulo = "Nueva versión disponible"
        if pUsarVentana:
            oAcepta = PreguntarVentana(oMensaje, pTitulo=oTitulo, pParent=pVentanaPadre)
        else:
            oAcepta = PreguntarConsola(oMensaje)
        if not oAcepta:
            return {
                "actualizado": False,
                "motivo": "cancelado",
                "version": oVersionPublicada or oVersionLocal,
            }

    try:
        oSync = SincronizarConGit(
            pDirectorioRaiz,
            oRepoUrl,
            oBranch,
            oGit,
            pAplicarCambios=True,
            pEsActualizacion=True,
        )
    except Exception as oError:
        return {
            "actualizado": False,
            "motivo": "error_git",
            "error": str(oError),
            "version": oVersionPublicada or oVersionLocal,
        }

    if not oSync.get("cambio"):
        oVerFinal = oVersionPublicada or oVersionLocal
        GuardarEstadoLocal(oDirectorioPs, pVersion=oVerFinal, pCommit=oSync.get("commit", ""))
        if oVersionPublicada:
            GuardarVersionClickOnce(pDirectorioRaiz, oVersionPublicada)
        return {
            "actualizado": False,
            "motivo": "al_dia",
            "version": oVerFinal,
            "auto_actualizar": oAutoActualizar,
        }

    oVerFinal = oVersionPublicada or oVersionLocal
    GuardarEstadoLocal(oDirectorioPs, pVersion=oVerFinal, pCommit=oSync.get("commit", ""))
    if oVersionPublicada:
        GuardarVersionClickOnce(pDirectorioRaiz, oVersionPublicada)
    return {
        "actualizado": True,
        "version": oVerFinal,
        "commit": oSync.get("commit"),
        "auto_actualizar": oAutoActualizar,
    }

# Función para informar resultado en consola con colores simples

def InformarResultadoActualizacion(pResultado):
    oMotivo = pResultado.get("motivo", "")
    if pResultado.get("actualizado"):
        oLinea = f"Actualización aplicada — versión {pResultado.get('version', '')}."
        if pResultado.get("commit"):
            oLinea += f" Commit {str(pResultado.get('commit'))[:12]}."
        print(oLinea)
        return
    if oMotivo == "al_dia":
        if pResultado.get("instalacion"):
            print("Proyecto al día con origin (instalación inicial).")
        elif pResultado.get("version"):
            print(f"Versión {pResultado.get('version')} (al día con origin).")
        return
    if oMotivo == "instalacion_git" and pResultado.get("actualizado"):
        print("Instalación desde git completada.")
        if pResultado.get("commit"):
            print(f"  Commit {str(pResultado.get('commit'))[:12]}.")
        return
    if oMotivo == "sin_url_repo":
        print("Falta DIAN_GIT_REPO_URL en .env.", file=sys.stderr)
        return
    if oMotivo == "sin_git":
        print("Git no está disponible. Ejecuta Check.bat para instalarlo.", file=sys.stderr)
        return
    if oMotivo == "cancelado":
        print("Actualización cancelada.")
        return
    oError = pResultado.get("error", oMotivo)
    print(f"No se pudo actualizar: {oError}", file=sys.stderr)
