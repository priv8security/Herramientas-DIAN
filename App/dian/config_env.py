"""Lectura y escritura de .env (compartido por consulta terceros y actualización git)."""
from pathlib import Path


class ConfigEnv:
    CLAVE_CARPETA_APP = "DIAN_CARPETA_APP"
    CLAVE_REPO_URL = "DIAN_GIT_REPO_URL"
    CLAVE_GIT_BRANCH = "DIAN_GIT_BRANCH"
    CLAVE_MENSAJE_DONACION_URL = "DIAN_MENSAJE_DONACION_URL"
    CLAVE_MASIVA_HILOS = "DIAN_MASIVA_HILOS"
    CLAVE_RECONSULTA_HILOS = "DIAN_RECONSULTA_HILOS"
    CLAVE_REPORTE_ERRORES_URL = "DIAN_REPORTE_ERRORES_URL"
    CLAVE_REPORTE_ERRORES_TOKEN = "DIAN_REPORTE_ERRORES_TOKEN"

    @staticmethod
    def leer_archivo(p_ruta_archivo):
        o_ruta = Path(p_ruta_archivo)
        o_variables = {}
        if not o_ruta.is_file():
            return o_variables
        try:
            o_texto = o_ruta.read_text(encoding="utf-8")
        except OSError:
            return o_variables
        for o_linea in o_texto.splitlines():
            o_linea = o_linea.strip()
            if not o_linea or o_linea.startswith("#"):
                continue
            if "=" not in o_linea:
                continue
            o_nombre, o_valor = o_linea.split("=", 1)
            o_nombre = o_nombre.strip()
            o_valor = o_valor.strip().strip('"').strip("'")
            if o_nombre:
                o_variables[o_nombre] = o_valor
        return o_variables

    @staticmethod
    def leer_raiz(p_directorio_raiz):
        o_raiz = Path(p_directorio_raiz).resolve()
        return ConfigEnv.leer_archivo(o_raiz / ".env")

    @staticmethod
    def ruta_env_proyecto(p_directorio_raiz, p_directorio_app=None):
        o_raiz = Path(p_directorio_raiz).resolve()
        o_app = Path(p_directorio_app).resolve() if p_directorio_app else o_raiz / "App"
        for o_candidato in (o_raiz / ".env", o_app / ".env"):
            if o_candidato.is_file():
                return o_candidato
        return o_raiz / ".env"

    @staticmethod
    def leer_proyecto(p_directorio_raiz, p_directorio_app=None):
        return ConfigEnv.leer_archivo(
            ConfigEnv.ruta_env_proyecto(p_directorio_raiz, p_directorio_app)
        )

    @staticmethod
    def actualizar_clave(p_destino, p_clave, p_valor):
        """p_destino: ruta a .env o carpeta raíz del proyecto (contiene .env)."""
        o_ruta = Path(p_destino).resolve()
        if o_ruta.is_dir():
            o_ruta = o_ruta / ".env"
        o_lineas = []
        if o_ruta.is_file():
            try:
                o_lineas = o_ruta.read_text(encoding="utf-8").splitlines()
            except OSError:
                o_lineas = []
        o_nueva = f'{p_clave}="{p_valor}"' if " " in p_valor else f"{p_clave}={p_valor}"
        o_reemplazado = False
        o_salida = []
        for o_linea in o_lineas:
            if o_linea.strip().startswith(f"{p_clave}="):
                o_salida.append(o_nueva)
                o_reemplazado = True
            else:
                o_salida.append(o_linea)
        if not o_reemplazado:
            if o_salida and o_salida[-1].strip():
                o_salida.append("")
            o_salida.append(o_nueva)
        try:
            o_ruta.parent.mkdir(parents=True, exist_ok=True)
            o_ruta.write_text("\n".join(o_salida) + "\n", encoding="utf-8")
        except OSError:
            pass
