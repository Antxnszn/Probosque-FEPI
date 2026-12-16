"""Comprobaciones estáticas de las restricciones arquitectónicas de los microservicios.

Solo usa la biblioteca estándar: analiza la sintaxis y los imports sin ejecutar el
código auditado ni conectarse a una base de datos. Las comprobaciones son
estructurales; el comportamiento funcional se valida con las pruebas de cada
servicio y con la comparación de OpenAPI.
"""

import ast
import shutil
import tempfile
from pathlib import Path

PROGRAMAS = {"CC", "PSA", "RHF", "PS", "MFS"}
SERVICIOS = {
    "convocatorias",
    "expediente-digital",
    "dictaminacion",
    "formalizacion-seguimiento",
    "metricas-cierre",
    "orquestador",
}
CAPAS = ("api", "infraestructura", "general", "programas")
PROHIBIDOS_EN_DOMINIO = {
    "fastapi",
    "sqlalchemy",
    "redis",
    "httpx",
    "pydantic",
    "psycopg",
    "asyncpg",
    "alembic",
}
REGISTROS_DE_POLITICA = {
    "POSTULACION",
    "VISITA",
    "PERIODO",
    "PAGO",
    "ADHESION",
    "INDICADORES",
    "COMITE",
    "DICTAMEN",
    "PREFERENCIA",
    "PARAMETROS",
    "MINISTRACIONES",
}
ESCRITURAS_DE_SESION = {"add", "commit", "flush", "execute", "delete", "rollback"}


def _modulos(app: Path) -> dict[str, Path]:
    modulos = {}
    for ruta in sorted(app.rglob("*.py")):
        if "__pycache__" in ruta.parts:
            continue
        relativo = ruta.relative_to(app.parent).with_suffix("")
        partes = list(relativo.parts)
        if partes[-1] == "__init__":
            partes = partes[:-1]
        modulos[".".join(partes)] = ruta
    return modulos


def _paquete(nombre: str, modulos: dict[str, Path]) -> str:
    """Devuelve el módulo importable más específico para un nombre."""
    partes = nombre.split(".")
    while partes:
        candidato = ".".join(partes)
        if candidato in modulos:
            return candidato
        partes = partes[:-1]
    return nombre


def _resolver_relativo(ruta: Path, nombre_modulo: str, nivel: int, modulo: str | None) -> str:
    """Convierte un import relativo en su nombre absoluto dentro de app."""
    partes = nombre_modulo.split(".")
    es_paquete = ruta.name == "__init__.py"
    paquete = partes if es_paquete else partes[:-1]
    if nivel > len(paquete):
        return ""
    base = paquete[: len(paquete) - (nivel - 1)]
    if modulo:
        base = [*base, *modulo.split(".")]
    return ".".join(base)


def _importados(ruta: Path, nombre_modulo: str, modulos: dict[str, Path]) -> set[str]:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
    destinos = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom):
            if nodo.level:
                base = _resolver_relativo(ruta, nombre_modulo, nodo.level, nodo.module)
            elif nodo.module and nodo.module.startswith("app"):
                base = nodo.module
            else:
                continue
            for alias in nodo.names:
                candidato = f"{base}.{alias.name}"
                destino = _paquete(candidato, modulos)
                destinos.add(destino if destino in modulos else _paquete(base, modulos))
        elif isinstance(nodo, ast.Import):
            for alias in nodo.names:
                if alias.name.startswith("app"):
                    destinos.add(_paquete(alias.name, modulos))
    return {destino for destino in destinos if destino in modulos}


def _nombres_importados(ruta: Path, nombre_modulo: str) -> set[str]:
    """Nombres completos importados, incluidos los relativos resueltos."""
    arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
    nombres = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom):
            if nodo.level:
                base = _resolver_relativo(ruta, nombre_modulo, nodo.level, nodo.module)
            elif nodo.module:
                base = nodo.module
            else:
                continue
            if base:
                nombres.add(base)
                nombres.update(f"{base}.{alias.name}" for alias in nodo.names)
        elif isinstance(nodo, ast.Import):
            nombres.update(alias.name for alias in nodo.names)
    return nombres


def _terceros(ruta: Path, nombre_modulo: str) -> set[str]:
    return {nombre.split(".")[0] for nombre in _nombres_importados(ruta, nombre_modulo)}


def _ciclos(grafo: dict[str, set[str]]) -> list[list[str]]:
    encontrados, estado, pila = [], {}, []

    def visitar(nodo: str) -> None:
        estado[nodo] = "visitando"
        pila.append(nodo)
        for destino in sorted(grafo.get(nodo, ())):
            if estado.get(destino) == "visitando":
                inicio = pila.index(destino)
                encontrados.append([*pila[inicio:], destino])
            elif estado.get(destino) is None:
                visitar(destino)
        pila.pop()
        estado[nodo] = "terminado"

    for nodo in sorted(grafo):
        if estado.get(nodo) is None:
            visitar(nodo)
    return encontrados


def _constantes(nodo: ast.AST) -> set[str]:
    return {
        item.value
        for item in ast.walk(nodo)
        if isinstance(item, ast.Constant) and isinstance(item.value, str)
    }


def _registros_de_programa(ruta: Path) -> list[tuple[str, set[str] | None]]:
    """Registros de políticas. `None` en claves significa que no se puede verificar."""
    arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
    registros: list[tuple[str, set[str] | None]] = []
    for nodo in arbol.body:
        if not isinstance(nodo, ast.Assign):
            continue
        for destino in nodo.targets:
            if not isinstance(destino, ast.Name):
                continue
            if isinstance(nodo.value, ast.Dict):
                claves = {
                    clave.value
                    for clave in nodo.value.keys
                    if isinstance(clave, ast.Constant) and isinstance(clave.value, str)
                }
                if claves and claves <= PROGRAMAS:
                    registros.append((destino.id, claves))
            elif isinstance(nodo.value, ast.DictComp):
                literales = _constantes(nodo.value) & PROGRAMAS
                if destino.id in REGISTROS_DE_POLITICA or (literales and literales != PROGRAMAS):
                    registros.append((destino.id, literales or None))
    return registros


def _coordinacion_en_routers(app: Path) -> list[str]:
    """Escrituras de sesión dentro de funciones de endpoint, que deben delegarse."""
    encontradas = []
    for ruta in sorted((app / "api" / "rutas").glob("*.py")):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        for nodo in arbol.body:
            if not isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            es_ruta = any(
                isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in {"get", "post", "put", "patch", "delete", "api_route"}
                for d in nodo.decorator_list
            )
            if not es_ruta:
                continue
            for llamada in ast.walk(nodo):
                if (
                    isinstance(llamada, ast.Call)
                    and isinstance(llamada.func, ast.Attribute)
                    and isinstance(llamada.func.value, ast.Name)
                    and llamada.func.value.id in {"db", "session"}
                    and llamada.func.attr in ESCRITURAS_DE_SESION
                ):
                    encontradas.append(f"api/rutas/{ruta.name}:{nodo.name} llama {llamada.func.value.id}.{llamada.func.attr}")
    return encontradas


def _importaciones_de_datos_en_routers(app: Path) -> list[str]:
    """Los routers no acceden a clientes internos ni a persistencia; solo a tipos de contrato."""
    encontradas = []
    for ruta in sorted((app / "api" / "rutas").glob("*.py")):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        for nodo in ast.walk(arbol):
            if not isinstance(nodo, ast.ImportFrom) or not nodo.module:
                continue
            if nodo.module.startswith("app.infraestructura.persistencia"):
                encontradas.append(f"api/rutas/{ruta.name}: importa {nodo.module}; debe delegar en aplicacion")
            elif nodo.module.startswith("app.infraestructura.clientes"):
                for importado in nodo.names:
                    if not importado.name[:1].isupper():
                        encontradas.append(
                            f"api/rutas/{ruta.name}: usa {importado.name} de {nodo.module}; debe delegar en aplicacion"
                        )
    return encontradas


def _ejercicio_del_reloj(app: Path) -> list[str]:
    """El ejercicio no se infiere de la fecha actual: debe venir del expediente."""
    encontrados = []
    for ruta in sorted(r for r in app.rglob("*.py") if "__pycache__" not in r.parts):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        for nodo in ast.walk(arbol):
            if not isinstance(nodo, ast.Attribute) or nodo.attr != "year":
                continue
            llamada = nodo.value
            if not isinstance(llamada, ast.Call):
                continue
            reloj = llamada.func.attr if isinstance(llamada.func, ast.Attribute) else getattr(llamada.func, "id", "")
            if reloj in {"today", "now", "utcnow"}:
                encontrados.append(f"{ruta.relative_to(app.parent)}:{nodo.lineno}: infiere el ejercicio del reloj")
    return encontrados


def _motores(db: Path) -> list[str]:
    """Una sola creación de motor por servicio, en su módulo de base de datos."""
    encontrados = []
    for ruta in sorted(db.rglob("*.py")):
        if "__pycache__" in ruta.parts:
            continue
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id == "create_engine":
                relativo = ruta.relative_to(db.parent)
                if relativo.as_posix() != "app/infraestructura/base_datos.py":
                    encontrados.append(f"{relativo}: crea un motor fuera de infraestructura/base_datos.py")
    return encontrados


def _capa(nombre: str) -> str:
    partes = nombre.split(".")
    return partes[1] if len(partes) > 1 else ""


def _rutas_en_main(app: Path) -> list[str]:
    """Rutas declaradas directamente en main.py, que debe ser solo composición."""
    arbol = ast.parse((app / "main.py").read_text(encoding="utf-8"))
    encontradas = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for decorador in nodo.decorator_list:
                if (
                    isinstance(decorador, ast.Call)
                    and isinstance(decorador.func, ast.Attribute)
                    and isinstance(decorador.func.value, ast.Name)
                    and decorador.func.value.id == "app"
                ):
                    encontradas.append(f"{decorador.func.attr} {nodo.name}")
    return encontradas


def _routers_montados(app: Path) -> set[str]:
    arbol = ast.parse((app / "main.py").read_text(encoding="utf-8"))
    alias = {}
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom) and nodo.module and nodo.module.startswith("app.api.rutas"):
            for importado in nodo.names:
                if importado.name == "router":
                    alias[importado.asname or importado.name] = nodo.module.split(".")[-1]
    montados = set()
    for nodo in ast.walk(arbol):
        if (
            isinstance(nodo, ast.Call)
            and isinstance(nodo.func, ast.Attribute)
            and nodo.func.attr == "include_router"
            and nodo.args
            and isinstance(nodo.args[0], ast.Name)
        ):
            montados.add(alias.get(nodo.args[0].id, nodo.args[0].id))
    return montados


def comprobar(servicio: Path) -> list[str]:
    """Devuelve las violaciones encontradas en services/<servicio>."""
    app = servicio / "app"
    violaciones = []
    if not app.is_dir():
        return [f"{servicio.name}: falta app/"]

    for capa in CAPAS:
        if not (app / capa).is_dir():
            violaciones.append(f"{servicio.name}: falta la capa {capa}/")
    if not (app / "main.py").is_file():
        violaciones.append(f"{servicio.name}: falta main.py")

    modulos = _modulos(app)
    grafo = {nombre: set() for nombre in modulos}
    for nombre, ruta in modulos.items():
        destinos = _importados(ruta, nombre, modulos)
        grafo[nombre] = destinos
        capa = _capa(nombre)
        for destino in destinos:
            destino_capa = _capa(destino)
            if destino_capa in {"api", "infraestructura", "aplicacion"} and capa in {"general", "programas"}:
                violaciones.append(f"{nombre}: el dominio importa la capa {destino_capa} ({destino})")
            if destino_capa == "api" and capa in {"aplicacion", "infraestructura"}:
                violaciones.append(f"{nombre}: {capa} importa la capa api ({destino})")
            if destino_capa == "aplicacion" and capa == "infraestructura":
                violaciones.append(f"{nombre}: infraestructura importa la capa aplicacion ({destino})")
        if capa in {"general", "programas"}:
            for tercero in sorted(_terceros(ruta, nombre) & PROHIBIDOS_EN_DOMINIO):
                violaciones.append(f"{nombre}: el dominio depende de {tercero}")
        if capa == "aplicacion":
            if "fastapi" in _terceros(ruta, nombre):
                violaciones.append(f"{nombre}: la aplicación depende de fastapi")
            if "HTTPException" in ruta.read_text(encoding="utf-8"):
                violaciones.append(f"{nombre}: la aplicación usa HTTPException")
        for importado in sorted(_nombres_importados(ruta, nombre)):
            partes = importado.split(".")
            if "services" in partes:
                violaciones.append(f"{nombre}: importa {importado} (frontera entre servicios)")

    for ciclo in _ciclos(grafo):
        violaciones.append("ciclo de imports: " + " -> ".join(ciclo))

    for ruta in _rutas_en_main(app):
        violaciones.append(f"main.py declara la ruta {ruta}; debe limitarse a componer")

    declarados = {p.stem for p in (app / "api" / "rutas").glob("*.py")} - {"__init__"}
    for faltante in sorted(declarados - _routers_montados(app)):
        violaciones.append(f"el router {faltante} no está montado en main.py")

    for nombre, ruta in modulos.items():
        if "programas" not in nombre.split("."):
            continue
        for registro, claves in _registros_de_programa(ruta):
            if claves is None:
                violaciones.append(f"{nombre}: el registro {registro} se construye por comprensión; declárelo literal")
            elif claves != PROGRAMAS:
                faltan = ", ".join(sorted(PROGRAMAS - claves))
                violaciones.append(f"{nombre}: el registro {registro} no declara los cinco programas (faltan {faltan})")

    violaciones.extend(_coordinacion_en_routers(app))
    violaciones.extend(_importaciones_de_datos_en_routers(app))
    violaciones.extend(_ejercicio_del_reloj(app))
    violaciones.extend(_motores(app))
    return violaciones


def autocomprobar(servicio: Path) -> list[str]:
    """Introduce violaciones controladas en una copia y devuelve las que no se detectan."""
    esperadas = [
        ("el dominio importa la capa infraestructura", "dominio hacia infraestructura"),
        ("el dominio importa la capa infraestructura", "import relativo"),
        ("no declara los cinco programas", "registro incompleto por comprensión"),
        ("ciclo de imports", "ciclo"),
        ("llama db.commit", "coordinación de sesión en router"),
        ("crea un motor fuera", "motor duplicado"),
        ("debe delegar en aplicacion", "cliente interno en router"),
        ("infiere el ejercicio del reloj", "ejercicio desde la fecha actual"),
    ]
    app = servicio / "app"
    with tempfile.TemporaryDirectory() as temporal:
        copia = Path(temporal) / servicio.name
        shutil.copytree(app, copia / "app", ignore=shutil.ignore_patterns("__pycache__", "*.docx", "*.json"))
        (copia / "app/general/_prueba_infra.py").write_text("from app.infraestructura.base_datos import Base\n")
        (copia / "app/general/_prueba_relativa.py").write_text("from ..infraestructura import base_datos\n")
        (copia / "app/programas/_prueba_registro.py").write_text(
            "REGISTRO = {clave: clave for clave in ('CC', 'PSA')}\n"
        )
        (copia / "app/general/_ciclo_a.py").write_text("from app.general import _ciclo_b\n")
        (copia / "app/general/_ciclo_b.py").write_text("from app.general import _ciclo_a\n")
        (copia / "app/api/rutas/_prueba_coordinacion.py").write_text(
            "from fastapi import APIRouter\n\nrouter = APIRouter()\n\n\n@router.get('/x')\ndef x(db=None):\n    db.commit()\n    return {}\n"
        )
        (copia / "app/infraestructura/_prueba_motor.py").write_text(
            "from sqlalchemy import create_engine\n\nmotor = create_engine('sqlite://')\n"
        )
        (copia / "app/api/rutas/_prueba_cliente.py").write_text(
            "from app.infraestructura.clientes.http import evaluar\n"
        )
        (copia / "app/general/_prueba_reloj.py").write_text(
            "from datetime import date\n\nEJERCICIO = date.today().year\n"
        )
        texto = "\n".join(comprobar(copia))
    faltan = []
    for fragmento, descripcion in esperadas:
        if fragmento not in texto:
            faltan.append(f"no se detectó: {descripcion}")
    return faltan
