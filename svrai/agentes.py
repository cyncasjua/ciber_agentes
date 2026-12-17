"""Preferencias y votos privados de los defensores."""
from collections.abc import Set
from dataclasses import dataclass
from math import isclose

from svrai.configuracion import COSTES, ORIGINAL, ROLES, Aviso, Escenario


@dataclass
class Agente:
    nombre: str
    peso_seguridad: float
    aviso_privado: Aviso
    riesgo: float | None = None
    intencion: str | None = None

    escenario: Escenario = ORIGINAL

    def coste(self, accion: str) -> float:
        assert self.riesgo is not None
        residual, impacto = self.escenario.efectos(accion)
        if self.nombre == "Identidad" and self.escenario.identidad_condicional:
            impacto *= 1 - self.riesgo
        return (self.peso_seguridad * self.riesgo * residual
                + (1 - self.peso_seguridad) * impacto)

    def propone(self) -> str:
        # El orden de COSTES desempata en favor de la intervención más leve.
        self.intencion = min(COSTES, key=self.coste)
        return self.intencion


class Defensor(Agente):
    """Recibe evidencias y evalúa cada propuesta según su propio coste."""

    def __init__(self, nombre):
        super().__init__(nombre, ROLES[nombre][0], None)

    def alegato(self, accion: str, favorita: str) -> str:
        if accion == favorita:
            return f"{self.argumento(accion)} Apoyo {accion}, con coste {self.coste(accion):.3f}."
        return (f"{self.argumento(accion)} Prefiero {favorita}: "
                f"coste {self.coste(favorita):.3f} frente a {self.coste(accion):.3f}.")

    def votar(self, propuesta: str, favorita: str, tolerancia: float) -> tuple[bool, float]:
        sobrecoste = self.coste(propuesta) - self.coste(favorita)
        acepta = sobrecoste <= tolerancia or isclose(sobrecoste, tolerancia, abs_tol=1e-12)
        self.intencion = propuesta if acepta else favorita
        return acepta, sobrecoste

    def contraproponer(self, propuesta: str, tratadas: Set[str]) -> str | None:
        coste_propuesta = self.coste(propuesta)
        opciones = (accion for accion in COSTES if accion not in tratadas
                    and self.coste(accion) < coste_propuesta)
        return min(opciones, key=self.coste, default=None)


class Seguridad(Defensor):
    def __init__(self):
        super().__init__("Seguridad")

    def argumento(self, accion: str) -> str:
        residual, _ = self.escenario.efectos(accion)
        return f"Estimo riesgo {self.riesgo:.1%} y residual {residual:.0%} con {accion}."


class Identidad(Defensor):
    def __init__(self):
        super().__init__("Identidad")

    def argumento(self, accion: str) -> str:
        aviso = "ausente" if self.aviso_privado is None else (
            "positivo" if self.aviso_privado else "negativo"
        )
        return f"Mi informe es {aviso}. Valoro el riesgo de restringir una cuenta legítima."


class Disponibilidad(Defensor):
    def __init__(self):
        super().__init__("Disponibilidad")

    def argumento(self, accion: str) -> str:
        _, impacto = self.escenario.efectos(accion)
        return f"El impacto de {accion} sobre el servicio es {impacto:.0%}."
