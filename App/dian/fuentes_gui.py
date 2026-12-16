from pathlib import Path

oNombreArchivoFaSolid = "fa-solid-900.ttf"

oCaracteresIconoGui = {
    "instalar": "\uf019",
    "masiva": "\uf0ca",
    "reconsultar": "\uf2f1",
    "borrar": "\uf2ed",
    "salir": "\uf2f5",
    "limpiar": "\uf12d",
    "editar": "\uf044",
    "detalle": "\uf05a",
    "actualizar": "\uf2f9",
}

# Colores de iconos (mismos tonos que los dibujos PPM legacy)
oColoresIconoGui = {
    "instalar": "#217546",
    "masiva": "#0066aa",
    "reconsultar": "#c86e0f",
    "borrar": "#b72d2d",
    "salir": "#464646",
    "limpiar": "#646464",
    "editar": "#0066aa",
    "detalle": "#5c5c5c",
    "actualizar": "#c86e0f",
}

oFuenteTextoBotonesGui = ("Segoe UI", 9)
oTamanoFuenteIconosGui = 12

oCaracterPruebaFaSolid = "\uf019"

# Función para la ruta de fa-solid-900.ttf en App/fonts

def RutaFuenteFaSolid(pDirectorioApp):
    return Path(pDirectorioApp).resolve() / "fonts" / oNombreArchivoFaSolid

# Función para el carácter Unicode de un icono de la barra

def CaracterIconoGui(pClave):
    return oCaracteresIconoGui.get(pClave, "")

def ColorIconoGui(pClave):
    return oColoresIconoGui.get(pClave, "#333333")

def _FamiliasFontAwesomeSolidCandidatas(pFamiliasTk):
    oVistas = set()
    oOrden = (
        "Font Awesome 6 Free Solid",
        "Font Awesome 6 Free",
        "Font Awesome 5 Free Solid",
        "Font Awesome 5 Free",
    )
    for oNombre in oOrden:
        if oNombre in pFamiliasTk:
            oVistas.add(oNombre)
    for oNombre in sorted(pFamiliasTk):
        oMayus = oNombre.casefold()
        if "font awesome" in oMayus and "solid" in oMayus:
            oVistas.add(oNombre)
    return list(oVistas)

def _FuenteMuestraIconosFa(pFuente):
    import tkinter.font as tkfont

    try:
        return pFuente.measure(oCaracterPruebaFaSolid) > 0
    except tkfont.TclError:
        return False

# Función para crear la fuente Font Awesome en tkinter (mantener referencia viva)

def CrearFuenteIconosGui(pVentana, pDirectorioApp, pTam=None):
    if pTam is None:
        pTam = oTamanoFuenteIconosGui
    import tkinter as tk
    import tkinter.font as tkfont

    oFamilias = tkfont.families()
    oIntentos = []

    oRuta = RutaFuenteFaSolid(pDirectorioApp)
    if oRuta.is_file():
        try:
            oIntentos.append(tkfont.Font(root=pVentana, file=str(oRuta), size=pTam))
        except (OSError, tk.TclError):
            pass

    for oFamilia in _FamiliasFontAwesomeSolidCandidatas(oFamilias):
        try:
            oIntentos.append(tkfont.Font(root=pVentana, family=oFamilia, size=pTam))
        except (OSError, tk.TclError):
            pass

    for oFuente in oIntentos:
        if _FuenteMuestraIconosFa(oFuente):
            return oFuente
    return None

def _ColoresBotonNativoTk(pMarco):
    import tkinter as tk

    oProbar = tk.Button(pMarco)
    oColores = {
        "bg": oProbar.cget("background"),
        "fg": oProbar.cget("foreground"),
        "activebackground": oProbar.cget("activebackground"),
        "activeforeground": oProbar.cget("activeforeground"),
        "disabledforeground": oProbar.cget("disabledforeground"),
    }
    oProbar.destroy()
    return oColores

def _AplicarEstadoBotonIcono(pMarco, pActivo, pColores):
    import tkinter as tk

    if pActivo:
        pMarco.config(relief=tk.RAISED, cursor="hand2", bg=pColores["bg"])
        pMarco._dian_activo = True
    else:
        pMarco.config(relief=tk.FLAT, cursor="arrow", bg=pColores["bg"])
        pMarco._dian_activo = False
    for oH in pMarco.winfo_children():
        if isinstance(oH, tk.Frame):
            oH.config(bg=pColores["bg"])
            for oN in oH.winfo_children():
                if isinstance(oN, tk.Label):
                    oFg = pColores["fg"] if pActivo else pColores["disabledforeground"]
                    oBg = pColores["bg"]
                    if not pActivo and getattr(oN, "_dian_color_icono", None):
                        oFg = pColores["disabledforeground"]
                    oN.config(bg=oBg, fg=oFg)

def ConfigurarEstadoBotonGuiIcono(pWidget, pActivo):
    if getattr(pWidget, "_dian_boton_icono", False):
        _AplicarEstadoBotonIcono(pWidget, pActivo, pWidget._dian_colores_boton)
        return
    if hasattr(pWidget, "configure"):
        import tkinter as tk

        pWidget.configure(state=tk.NORMAL if pActivo else tk.DISABLED)

def CrearBotonGuiConIcono(
    pMarco,
    pTexto,
    pClaveIcono,
    pComando,
    pFuenteIconosFa=None,
    pIconosPpm=None,
    pPadxInterior=(6, 8),
    pPadxVertical=3,
    pLado=None,
    pPadxExterno=None,
):
    """Un solo control tipo botón: icono FA (color) + texto Segoe UI, o PPM legacy."""
    import tkinter as tk

    oPack = {}
    if pLado is not None:
        oPack["side"] = pLado
    if pPadxExterno is not None:
        oPack["padx"] = pPadxExterno

    oCaracter = CaracterIconoGui(pClaveIcono) if pFuenteIconosFa else ""
    if pFuenteIconosFa and oCaracter:
        oColores = _ColoresBotonNativoTk(pMarco)
        oCont = tk.Frame(
            pMarco,
            relief=tk.RAISED,
            bd=1,
            bg=oColores["bg"],
            cursor="hand2",
        )
        oCont._dian_boton_icono = True
        oCont._dian_colores_boton = oColores
        oCont._dian_activo = True
        oCont._dian_comando = pComando

        oInner = tk.Frame(oCont, bg=oColores["bg"])
        oInner.pack(padx=1, pady=1)

        oLblIcono = tk.Label(
            oInner,
            text=oCaracter,
            font=pFuenteIconosFa,
            fg=ColorIconoGui(pClaveIcono),
            bg=oColores["bg"],
            cursor="hand2",
        )
        oLblIcono._dian_color_icono = True
        oLblIcono.pack(side=tk.LEFT, padx=(pPadxInterior[0], 4))
        oLblTexto = tk.Label(
            oInner,
            text=pTexto,
            font=oFuenteTextoBotonesGui,
            fg=oColores["fg"],
            bg=oColores["bg"],
            cursor="hand2",
        )
        oLblTexto.pack(side=tk.LEFT, padx=(0, pPadxInterior[1]))

        def _EjecutarSiActivo(_e=None):
            if oCont._dian_activo:
                oCont._dian_comando()

        def _Pulsar(_e):
            if oCont._dian_activo:
                oCont.config(relief=tk.SUNKEN)

        def _Soltar(_e):
            if oCont._dian_activo:
                oCont.config(relief=tk.RAISED)
                _EjecutarSiActivo()

        for oW in (oCont, oInner, oLblIcono, oLblTexto):
            oW.bind("<Button-1>", _Pulsar)
            oW.bind("<ButtonRelease-1>", _Soltar)

        if oPack:
            oCont.pack(**oPack)
        return oCont

    oKw = {
        "text": pTexto,
        "font": oFuenteTextoBotonesGui,
        "command": pComando,
        "padx": pPadxInterior[0],
        "pady": pPadxVertical,
    }
    if pIconosPpm and pClaveIcono in pIconosPpm:
        oKw["text"] = f" {pTexto}"
        oKw["image"] = pIconosPpm[pClaveIcono]
        oKw["compound"] = tk.LEFT
    oBtn = tk.Button(pMarco, **oKw)
    if oPack:
        oBtn.pack(**oPack)
    return oBtn