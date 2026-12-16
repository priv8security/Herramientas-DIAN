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

oCaracterPruebaFaSolid = "\uf019"

# Función para la ruta de fa-solid-900.ttf en App/fonts

def RutaFuenteFaSolid(pDirectorioApp):
    return Path(pDirectorioApp).resolve() / "fonts" / oNombreArchivoFaSolid

# Función para el carácter Unicode de un icono de la barra

def CaracterIconoGui(pClave):
    return oCaracteresIconoGui.get(pClave, "")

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

def CrearFuenteIconosGui(pVentana, pDirectorioApp, pTam=11):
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