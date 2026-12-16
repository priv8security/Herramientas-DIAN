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