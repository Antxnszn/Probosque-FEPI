from app.general.numeros import cantidad, numero
from app.general.priorizacion import Candidatura, Lugar, Preferencia


def lugar(fila: Candidatura) -> Lugar:
    visita = fila.visita
    cobertura = numero(visita.get("cobertura_copa"))
    baja = cobertura is not None and 0 <= cobertura <= 30
    campos = ("rhf_2023_sobrevivencia", "rhf_2024_sobrevivencia", "rhf_2025_sobrevivencia", "sobrevivencia")
    sobre = max(0, *(numero(visita.get(k)) or 0 for k in campos))
    uno = fila.cantidades.get("modalidad_uno", 0) > 0
    factores = [
        "cobertura de 0 a 30 %" if baja else "sin cobertura en el rango de 0 a 30 %",
        f"sobrevivencia de {cantidad(sobre)} %" if sobre else "sin sobrevivencia",
        "modalidad uno" if uno else "sin modalidad uno",
        fila.texto_grupo,
    ]
    return Lugar(
        (int(baja), sobre, int(uno), fila.hectareas or 0, fila.rango),
        (
            f"En Restauración el recurso se asigna por la fecha de registro. En el mismo día se prefiere {', '.join(factores)} "
            "y la mayor superficie. Cuenca, manantial y suelo preparado no están en el expediente."
        ),
    )


PREFERENCIA = Preferencia(lugar, por_dia=True)
