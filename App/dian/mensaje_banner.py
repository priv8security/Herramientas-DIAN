"""Mensaje configurable en la GUI (p. ej. donación), desde URL en .env."""
import html
import queue
import re
import threading
import time
import webbrowser
from urllib.parse import urlparse, urlunparse

from dian.config_env import ConfigEnv

oCabecerasHttp = {
    "User-Agent": "Herramientas-DIAN/consulta-terceros",
    "Accept": "text/plain,text/html,*/*",
    "Cache-Control": "no-cache, no-store, must-revalidate",
    "Pragma": "no-cache",
}

_oPatronEnlaceHtml = re.compile(
    r"<a\s+[^>]*?\bhref\s*=\s*([\"'])(.*?)\1[^>]*?>(.*?)</a\s*>",
    re.IGNORECASE | re.DOTALL,
)

_oPatronNegritaHtml = re.compile(
    r"<\s*(?:b|strong)\b[^>]*>(.*?)</\s*(?:b|strong)\s*>",
    re.IGNORECASE | re.DOTALL,
)

def _QuitarBomTexto(pTexto):
    if not pTexto:
        return pTexto
    return pTexto.lstrip("\ufeff")

def _RepararUtf8LeidoComoLatin1(pTexto):
    """Corrige mojibake típico (Â¿, EscrÃ­beme) cuando UTF-8 se interpretó como Latin-1."""
    if not pTexto or not re.search(r"Ã.|Â.", pTexto):
        return pTexto
    try:
        return pTexto.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return pTexto

def _PrepararTextoBannerVisible(pTexto):
    if pTexto is None:
        return ""
    oTexto = _RepararUtf8LeidoComoLatin1(str(pTexto))
    oTexto = html.unescape(oTexto)
    return oTexto.replace("\xa0", " ")

def _LineasUtilesBanner(pTexto):
    oLineas = []
    for oLinea in (pTexto or "").splitlines():
        oLimpia = oLinea.strip()
        if not oLimpia or oLimpia.startswith("#"):
            continue
        oLineas.append(oLimpia)
    return oLineas

def _PareceContenidoHtml(pCuerpo):
    return bool(
        re.search(r"<\s*a\b", pCuerpo, re.IGNORECASE)
        or re.search(r"<\s*br\b", pCuerpo, re.IGNORECASE)
        or re.search(r"<\s*p\b", pCuerpo, re.IGNORECASE)
        or re.search(r"<\s*(?:b|strong)\b", pCuerpo, re.IGNORECASE)
    )

def _SimplificarHtmlBanner(pHtml):
    oHtml = pHtml or ""
    oHtml = re.sub(r"<br\s*/?>", "\n", oHtml, flags=re.IGNORECASE)
    oHtml = re.sub(r"</?p\s*>", "", oHtml, flags=re.IGNORECASE)
    oHtml = re.sub(r"</?div\s*>", "", oHtml, flags=re.IGNORECASE)
    return oHtml.strip()

def NormalizarContenidoBanner(pTexto):
    oTexto = _PrepararTextoBannerVisible(_QuitarBomTexto(pTexto or ""))
    oLineas = _LineasUtilesBanner(oTexto)
    if not oLineas:
        return None
    oCuerpo = "\n".join(oLineas)
    if _PareceContenidoHtml(oCuerpo):
        oCuerpo = "".join(oLineas)
        return {"modo": "html", "html": _SimplificarHtmlBanner(oCuerpo)}
    oPlano = " ".join(oLineas).strip()
    return {"modo": "texto", "texto": oPlano} if oPlano else None

def TextoDesdeContenidoBanner(pTexto):
    oDatos = NormalizarContenidoBanner(pTexto)
    if not oDatos:
        return ""
    if oDatos["modo"] == "texto":
        return oDatos["texto"]
    return _TextoPlanoDesdeHtml(oDatos["html"])

def _TextoPlanoDesdeHtml(pHtml):
    oPartes = []
    for oToken in _TokensDesdeHtml(pHtml):
        if oToken[0] == "texto":
            oPartes.append(oToken[1])
        elif oToken[0] == "enlace":
            for oSub in oToken[1]:
                oPartes.append(oSub[1])
    return "".join(oPartes).strip()

def _QuitarEtiquetasSueltas(pTexto):
    return re.sub(r"<[^>]+>", "", pTexto or "")

def _TextoPlanoRecortado(pTexto, pRecortarIzquierda=False, pRecortarDerecha=False):
    oTexto = _PrepararTextoBannerVisible(_QuitarEtiquetasSueltas(pTexto))
    if pRecortarIzquierda:
        oTexto = oTexto.lstrip()
    if pRecortarDerecha:
        oTexto = oTexto.rstrip()
    return oTexto

def _EsMatchEnlace(pMatch):
    if not pMatch:
        return False
    return pMatch.group(0).lstrip().lower().startswith("<a")

def _TokensDesdeHtml(pHtml, pEnNegrita=False):
    oHtml = _SimplificarHtmlBanner(pHtml)
    if not oHtml:
        return []
    oPos = 0
    oSalida = []

    def _AgregarTexto(pTexto, pNegrita):
        oTexto = pTexto or ""
        if not oTexto:
            return
        oSalida.append(("texto", oTexto, pNegrita or pEnNegrita))

    while oPos < len(oHtml):
        oMatchA = _oPatronEnlaceHtml.search(oHtml, oPos)
        oMatchB = _oPatronNegritaHtml.search(oHtml, oPos)
        oCandidatos = []
        if oMatchA:
            oCandidatos.append(oMatchA)
        if oMatchB:
            oCandidatos.append(oMatchB)
        if not oCandidatos:
            _AgregarTexto(
                _TextoPlanoRecortado(oHtml[oPos:], pRecortarIzquierda=False, pRecortarDerecha=True),
                pEnNegrita,
            )
            break
        oMatch = min(oCandidatos, key=lambda m: m.start())
        if oMatch.start() > oPos:
            _AgregarTexto(
                _TextoPlanoRecortado(
                    oHtml[oPos : oMatch.start()],
                    pRecortarIzquierda=(oPos == 0),
                    pRecortarDerecha=False,
                ),
                pEnNegrita,
            )
        if _EsMatchEnlace(oMatch):
            oUrl = html.unescape((oMatch.group(2) or "").strip())
            oInterior = oMatch.group(3) or ""
            oHijos = _TokensDesdeHtml(oInterior, pEnNegrita)
            oEtiquetas = [t for t in oHijos if t[0] == "texto" and t[1]]
            if oUrl:
                if not oEtiquetas:
                    oEtiquetas = [("texto", oUrl, False)]
                oSalida.append(("enlace", oEtiquetas, oUrl))
        else:
            oSalida.extend(_TokensDesdeHtml(oMatch.group(1) or "", True))
        oPos = oMatch.end()

    return oSalida

def UrlMensajeDonacion(pDirectorioRaiz, pDirectorioApp=None):
    oEnv = ConfigEnv.leer_proyecto(pDirectorioRaiz, pDirectorioApp)
    return (oEnv.get(ConfigEnv.CLAVE_MENSAJE_DONACION_URL) or "").strip()

def _UrlPeticionSinCache(pUrl):
    oUrl = (pUrl or "").strip()
    if not oUrl:
        return oUrl
    oPartes = urlparse(oUrl)
    oSufijo = f"_={int(time.time())}"
    oQuery = oPartes.query
    oNuevaQuery = f"{oQuery}&{oSufijo}" if oQuery else oSufijo
    return urlunparse(
        (
            oPartes.scheme,
            oPartes.netloc,
            oPartes.path,
            oPartes.params,
            oNuevaQuery,
            oPartes.fragment,
        )
    )

def _TextoDesdeRespuestaHttp(oResponse):
    oBytes = oResponse.content or b""
    if not oBytes:
        return ""
    if oBytes.startswith(b"\xef\xbb\xbf"):
        oBytes = oBytes[3:]
    for oCodificacion in ("utf-8", "cp1252", "latin-1"):
        try:
            oTexto = oBytes.decode(oCodificacion)
            return _PrepararTextoBannerVisible(oTexto)
        except UnicodeDecodeError:
            continue
    return _PrepararTextoBannerVisible(oBytes.decode("utf-8", errors="replace"))

def ObtenerBannerRemoto(pDirectorioRaiz, pDirectorioApp=None, pTimeout=12, pReintentos=4):
    oUrl = UrlMensajeDonacion(pDirectorioRaiz, pDirectorioApp)
    if not oUrl:
        return None
    try:
        import requests
    except ImportError:
        return None
    for oIntento in range(max(1, int(pReintentos))):
        try:
            oResponse = requests.get(
                _UrlPeticionSinCache(oUrl),
                timeout=pTimeout,
                headers=oCabecerasHttp,
            )
            oResponse.raise_for_status()
            return NormalizarContenidoBanner(_TextoDesdeRespuestaHttp(oResponse))
        except Exception:
            if oIntento + 1 < pReintentos:
                time.sleep(0.4 * (oIntento + 1))
    return None

_oCargasBannerPorVentana = {}

def ReiniciarProgramacionBanner(pVentana):
    """Permite volver a descargar si el marco no quedó en pantalla."""
    if pVentana is None:
        return
    _oCargasBannerPorVentana.pop(id(pVentana), None)

def ProgramarCargaBannerConReintentos(
    pVentana,
    pMostrarContenido,
    pDirectorioRaiz,
    pDirectorioApp=None,
    pMaxIntentos=8,
    pSegundosEntreIntentos=2.0,
):
    """
    Descarga el banner en hilos y llama pMostrarContenido(contenido) en el hilo Tk.
    pMostrarContenido debe devolver True si el banner quedó visible.
    """
    if pVentana is None or not UrlMensajeDonacion(pDirectorioRaiz, pDirectorioApp):
        return

    oClave = id(pVentana)
    if oClave in _oCargasBannerPorVentana:
        oEstado = _oCargasBannerPorVentana[oClave]
        if not oEstado["visible"]:
            oEstado["intentos"] = min(oEstado["intentos"], pMaxIntentos - 1)
            pVentana.after(100, _oCargasBannerPorVentana[oClave]["_iniciar"])
        return

    oEstado = {"visible": False, "intentos": 0}
    oLock = threading.Lock()

    def _ProgramarSiguienteIntento():
        with oLock:
            if oEstado["visible"] or oEstado["intentos"] >= pMaxIntentos:
                return
            oEstado["intentos"] += 1
            oN = oEstado["intentos"]
        oEsperaMs = max(400, int(pSegundosEntreIntentos * 1000 * min(oN, 3)))
        pVentana.after(oEsperaMs, _IniciarDescarga)

    def _AplicarResultadoDescarga(pRemoto):
        with oLock:
            if oEstado["visible"]:
                return
        if pRemoto and pMostrarContenido(pRemoto):
            with oLock:
                oEstado["visible"] = True
            return
        _ProgramarSiguienteIntento()

    def _EsperarResultadoEnHiloPrincipal(oCola):
        try:
            oRemoto = oCola.get_nowait()
        except queue.Empty:
            pVentana.after(50, lambda: _EsperarResultadoEnHiloPrincipal(oCola))
            return
        _AplicarResultadoDescarga(oRemoto)

    def _IniciarDescarga():
        with oLock:
            if oEstado["visible"]:
                return

        oCola = queue.Queue(maxsize=1)

        def _Hilo():
            # Un intento corto por hilo; ProgramarCargaBannerConReintentos reintenta en fondo.
            try:
                oRemoto = ObtenerBannerRemoto(
                    pDirectorioRaiz,
                    pDirectorioApp,
                    pTimeout=8,
                    pReintentos=1,
                )
            except Exception:
                oRemoto = None
            try:
                oCola.put(oRemoto, block=False)
            except queue.Full:
                pass

        threading.Thread(target=_Hilo, daemon=True).start()
        pVentana.after(50, lambda: _EsperarResultadoEnHiloPrincipal(oCola))

    oEstado["_iniciar"] = _IniciarDescarga
    _oCargasBannerPorVentana[oClave] = oEstado
    pVentana.after(50, _IniciarDescarga)

_oColorFondoBannerGui = "#e8f5e9"
_oColorTextoBannerGui = "#1b5e20"
_oColorEnlaceBannerGui = "#0d5c1f"


def ConstruirBannerEnMarco(pMarco, pContenido, pWraplength=860):
    """Banner con Labels (más fiable que Text en Windows / pythonw)."""
    import tkinter as tk

    oFondo = _oColorFondoBannerGui
    for oHijo in list(pMarco.winfo_children()):
        oHijo.destroy()
    if not pContenido:
        return False
    oWrap = max(220, int(pWraplength or 860))
    oFuente = ("Segoe UI", 9)
    oFuenteNegrita = ("Segoe UI", 9, "bold")

    if pContenido.get("modo") == "texto":
        oTexto = _PrepararTextoBannerVisible(pContenido.get("texto", "")).strip()
        if not oTexto:
            return False
        tk.Label(
            pMarco,
            text=oTexto,
            font=oFuente,
            fg=_oColorTextoBannerGui,
            bg=oFondo,
            wraplength=oWrap,
            justify=tk.RIGHT,
            anchor=tk.E,
        ).pack(fill=tk.X, anchor=tk.E)
        return True

    oTokens = _TokensDesdeHtml(pContenido.get("html", ""))
    if not oTokens:
        return False
    oLinea = tk.Frame(pMarco, bg=oFondo)
    oLinea.pack(fill=tk.X, anchor=tk.E)
    oInner = tk.Frame(oLinea, bg=oFondo)
    oInner.pack(side=tk.RIGHT, anchor=tk.E)

    def _AgregarTexto(pTexto, pNegrita=False):
        if not (pTexto or "").strip():
            return
        tk.Label(
            oInner,
            text=pTexto,
            font=oFuenteNegrita if pNegrita else oFuente,
            fg=_oColorTextoBannerGui,
            bg=oFondo,
        ).pack(side=tk.LEFT)

    def _AgregarEnlace(pPartes, pUrl):
        oPartesTexto = [oP for oP in pPartes if len(oP) >= 2 and oP[1]]
        oTextoEnlace = "".join(oP[1] for oP in oPartesTexto)
        if not oTextoEnlace:
            oTextoEnlace = pUrl
        oNegrita = any(len(oP) > 2 and oP[2] for oP in oPartesTexto)
        oLbl = tk.Label(
            oInner,
            text=oTextoEnlace,
            font=oFuenteNegrita if oNegrita else oFuente,
            fg=_oColorEnlaceBannerGui,
            bg=oFondo,
            cursor="hand2",
            underline=1,
        )
        oLbl.pack(side=tk.LEFT)
        oLbl.bind("<Button-1>", lambda _e, u=pUrl: _AbrirEnlaceSeguro(u))

    for oToken in oTokens:
        if oToken[0] == "texto":
            _AgregarTexto(oToken[1], oToken[2])
        else:
            _AgregarEnlace(oToken[1], oToken[2])
    return bool(oInner.winfo_children())


def _ColumnasTextoBannerParaPixeles(pWidget, pAnchoPixeles):
    """Ancho del Text en caracteres según píxeles (no usar width=1: deja el widget a 1 px)."""
    import tkinter.font as tkfont

    oAncho = int(pAnchoPixeles)
    if oAncho <= 80:
        return None
    oFuente = tkfont.Font(font=pWidget.cget("font"))
    oAnchoChar = max(1, oFuente.measure("0"))
    return max(28, min(140, int((oAncho - 32) / oAnchoChar)))

def _AbrirEnlaceSeguro(pUrl):
    oUrl = (pUrl or "").strip()
    if not oUrl:
        return
    if not re.match(r"^https?://", oUrl, re.IGNORECASE):
        return
    try:
        webbrowser.open(oUrl)
    except OSError:
        pass

def AplicarContenidoBannerEnTextoTk(pWidget, pContenido, pAnchoPixeles=None):
    import tkinter as tk

    if not pContenido:
        return False

    try:
        pWidget.configure(state=tk.NORMAL)
        pWidget.delete("1.0", tk.END)
    except tk.TclError:
        return False

    try:
        return _AplicarContenidoBannerEnTextoTkInterno(
            pWidget, pContenido, pAnchoPixeles
        )
    except Exception:
        return False

def _AplicarContenidoBannerEnTextoTkInterno(pWidget, pContenido, pAnchoPixeles=None):
    import tkinter as tk

    for oTag in pWidget.tag_names():
        if oTag.startswith("banner_"):
            pWidget.tag_delete(oTag)

    oColorTexto = "#1b5e20"
    oColorEnlace = "#0d5c1f"
    oFuenteBase = pWidget.cget("font")
    if isinstance(oFuenteBase, str):
        oFamilia = oFuenteBase
        oTam = 9
    else:
        oFamilia = oFuenteBase[0]
        oTam = oFuenteBase[1]
    pWidget.tag_configure("banner_cuerpo", foreground=oColorTexto, justify=tk.RIGHT)
    pWidget.tag_configure(
        "banner_negrita",
        foreground=oColorTexto,
        font=(oFamilia, oTam, "bold"),
        justify=tk.RIGHT,
    )
    pWidget.tag_configure(
        "banner_enlace",
        foreground=oColorEnlace,
        underline=True,
        justify=tk.RIGHT,
    )
    pWidget.tag_configure(
        "banner_enlace_negrita",
        foreground=oColorEnlace,
        underline=True,
        font=(oFamilia, oTam, "bold"),
        justify=tk.RIGHT,
    )

    oIdxEnlace = 0

    def _NecesitaEspacioAntesContinuacion(pTexto):
        if pWidget.compare("end-1c", "<=", "1.0"):
            return False
        oUltimo = pWidget.get("end-2c", "end-1c")
        oSiguiente = (pTexto or "")[:1]
        if not oUltimo or not oSiguiente or oUltimo.isspace() or oSiguiente.isspace():
            return False
        return oUltimo.isalnum() and oSiguiente.isalnum()

    def _InsertarTexto(pTexto, pNegrita=False):
        if not pTexto:
            return
        if _NecesitaEspacioAntesContinuacion(pTexto):
            pWidget.insert(tk.END, " ", ("banner_cuerpo",))
        oTag = "banner_negrita" if pNegrita else "banner_cuerpo"
        pWidget.insert(tk.END, pTexto, (oTag,))

    def _NecesitaEspacioAntesDeEnlace():
        if pWidget.compare("end-1c", "<=", "1.0"):
            return False
        oUltimo = pWidget.get("end-2c", "end-1c")
        return bool(oUltimo) and not oUltimo.isspace()

    def _InsertarPartesEnlace(pPartes, pUrl):
        nonlocal oIdxEnlace
        oTagUnico = f"banner_enlace_{oIdxEnlace}"
        oIdxEnlace += 1
        for _oTipo, oTexto, oNegrita in pPartes:
            oTags = ("banner_enlace_negrita", oTagUnico) if oNegrita else ("banner_enlace", oTagUnico)
            pWidget.insert(tk.END, oTexto, oTags)
        pWidget.tag_bind(
            oTagUnico,
            "<Button-1>",
            lambda _e, u=pUrl: _AbrirEnlaceSeguro(u),
        )
        pWidget.tag_bind(oTagUnico, "<Enter>", lambda _e: pWidget.configure(cursor="hand2"))
        pWidget.tag_bind(oTagUnico, "<Leave>", lambda _e: pWidget.configure(cursor="arrow"))

    if pContenido.get("modo") == "texto":
        _InsertarTexto(_PrepararTextoBannerVisible(pContenido.get("texto", "")))
    else:
        for oToken in _TokensDesdeHtml(pContenido.get("html", "")):
            if oToken[0] == "texto":
                _InsertarTexto(oToken[1], oToken[2])
            else:
                if _NecesitaEspacioAntesDeEnlace():
                    _InsertarTexto(" ")
                _InsertarPartesEnlace(oToken[1], oToken[2])

    oTextoFinal = pWidget.get("1.0", tk.END).strip()
    if not oTextoFinal:
        pWidget.delete("1.0", tk.END)
        return False

    oColumnas = _ColumnasTextoBannerParaPixeles(pWidget, pAnchoPixeles)
    if oColumnas:
        pWidget.configure(width=oColumnas)
    pWidget.update_idletasks()
    oLineas = int(pWidget.index("end-1c").split(".")[0])
    pWidget.configure(height=max(1, min(oLineas, 6)))
    return True

def BloquearEdicionTextoBanner(pWidget):
    import tkinter as tk

    def _EvitarEdicion(_oEvento):
        return "break"

    def _ClicFueraDeEnlace(oEvento):
        oTags = pWidget.tag_names(f"@{oEvento.x},{oEvento.y}")
        if any(oTag.startswith("banner_enlace_") for oTag in oTags):
            return
        return "break"

    pWidget.bind("<Key>", _EvitarEdicion)
    pWidget.bind("<Button-1>", _ClicFueraDeEnlace, add="+")
    pWidget.configure(cursor="arrow")
