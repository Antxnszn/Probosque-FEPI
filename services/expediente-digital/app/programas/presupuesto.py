"""Referencias observadas en presupuesto.py (67201f3), sin extrapolar a otros ejercicios."""

from dataclasses import dataclass

from app.programas import seleccionar

EJERCICIO_BASE = 2026


@dataclass(frozen=True)
class Partida:
    nombre: str
    corto: str
    inicial: int
    recurso: str = "ordinario"
    aclaracion: str = ""

    def nota(self, asignada: bool, ejercicio: int = EJERCICIO_BASE) -> str:
        if self.recurso == "fideicomiso":
            return "Fideicomiso FIPASAHEM. El reintegro queda en esa cuenta y no pasa a un presupuesto ordinario."
        base = "Bolsa asignada al ejercicio." if asignada else f"Suma de listas publicadas {ejercicio}."
        return f"{base} {self.aclaracion}".strip()

    def inicial_de(self, ejercicio: int) -> int:
        """Solo el ejercicio base tiene referencias iniciales observadas.

        Para otro ejercicio la bolsa empieza en cero hasta que se registre la
        asignación autorizada. No se extrapola el monto de 2026.
        """
        return self.inicial if ejercicio == EJERCICIO_BASE else 0


# Son referencias iniciales del ejercicio 2026. Una bolsa registrada reemplaza la base.
# El ejercicio no se infiere de la fecha actual (EXT-02).
PARTIDAS_2026 = {
    "CC": Partida("Capturando Carbono", "Carbono", 7_941_680),
    "PSA": Partida("PSAHEM", "PSAHEM", 148_901_391, recurso="fideicomiso"),
    "RHF": Partida("Restauración Hidrológico-Forestal", "Restauración", 27_395_045,
                   aclaracion="La planta de vivero es recurso en especie y no entra a esta bolsa."),
    "PS": Partida("Plantaciones Sustentables", "Plantaciones", 3_743_600,
                  aclaracion="El concepto III es planta y asesoría y no entra a esta bolsa."),
    "MFS": Partida("Manejo Forestal Sustentable", "Manejo", 4_058_600),
}

PROGRAMAS = tuple(PARTIDAS_2026)


def partida_de(programa: str) -> Partida:
    return seleccionar(PARTIDAS_2026, programa)
