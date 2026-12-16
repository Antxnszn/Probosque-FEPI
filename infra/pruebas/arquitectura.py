"""Comprobaciones estáticas de las restricciones arquitectónicas de los microservicios.

Solo usa la biblioteca estándar: analiza la sintaxis y los imports sin ejecutar el
código auditado ni conectarse a una base de datos.
"""

import ast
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


def _importados(ruta: Path, modulos: dict[str, Path]) -> set[str]:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
    destinos = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom) and nodo.module and nodo.module.startswith("app"):
            base = nodo.module
            for alias in nodo.names:
                candidato = f"{base}.{alias.name}"
                destino = _paquete(candidato, modulos)
                destinos.add(destino if destino in modulos else _paquete(base, modulos))
        elif isinstance(nodo, ast.Import):
            for alias in nodo.names:
                if alias.name.startswith("app"):
                    destinos.add(_paquete(alias.name, modulos))
    return {destino for destino in destinos if destino in modulos}


def _nombres_importados(ruta: Path) -> set[str]:
    """Nombres completos importados, para detectar referencias a otros servicios."""
    arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
    nombres = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom) and nodo.module:
            nombres.add(nodo.module)
            nombres.update(f"{nodo.module}.{alias.name}" for alias in nodo.names)
        elif isinstance(nodo, ast.Import):
            nombres.update(alias.name for alias in nodo.names)
    return nombres


def _terceros(ruta: Path) -> set[str]:
    return {nombre.split(".")[0] for nombre in _nombres_importados(ruta)}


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


def _registros_de_programa(ruta: Path) -> list[tuple[str, set[str]]]:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
    registros = []
    for nodo in arbol.body:
        if not isinstance(nodo, ast.Assign) or not isinstance(nodo.value, ast.Dict):
            continue
        for destino in nodo.targets:
            if not isinstance(destino, ast.Name):
                continue
            claves = {clave.value for clave in nodo.value.keys if isinstance(clave, ast.Constant) and isinstance(clave.value, str)}
            if claves and claves <= PROGRAMAS:
                registros.append((destino.id, claves))
    return registros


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
        destinos = _importados(ruta, modulos)
        grafo[nombre] = destinos
        capa = _capa(nombre)
        for destino in destinos:
            if _capa(destino) == "api" and capa in {"general", "programas"}:
                violaciones.append(f"{nombre}: el dominio importa la capa api ({destino})")
            if _capa(destino) == "api" and capa in {"aplicacion", "infraestructura"}:
                violaciones.append(f"{nombre}: {capa} importa la capa api ({destino})")
            if _capa(destino) == "aplicacion" and capa in {"general", "programas", "infraestructura"}:
                violaciones.append(f"{nombre}: {capa} importa la capa aplicacion ({destino})")
        if capa in {"general", "programas"}:
            for tercero in sorted(_terceros(ruta) & PROHIBIDOS_EN_DOMINIO):
                violaciones.append(f"{nombre}: el dominio depende de {tercero}")
        if capa == "aplicacion":
            if "fastapi" in _terceros(ruta):
                violaciones.append(f"{nombre}: la aplicación depende de fastapi")
            if "HTTPException" in ruta.read_text(encoding="utf-8"):
                violaciones.append(f"{nombre}: la aplicación usa HTTPException")
        importados = _nombres_importados(ruta)
        for importado in sorted(importados):
            partes = importado.split(".")
            if "services" in partes or "sys" == partes[0]:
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
            if claves != PROGRAMAS:
                faltan = ", ".join(sorted(PROGRAMAS - claves))
                violaciones.append(f"{nombre}: el registro {registro} no declara los cinco programas (faltan {faltan})")

    return violaciones
