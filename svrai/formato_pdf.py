"""Formato de página y números de la memoria."""

from textwrap import wrap

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt


TINTA = "#17243A"
MUTED = "#466175"
ACENTO = "#007A76"


class Pagina:
    def __init__(self, numero, seccion):
        self.fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
        self.y = 0.885
        self.texto(0.09, 0.94, "SVRAI  /  MEMORIA EXPERIMENTAL", 10, ACENTO, "bold")
        self.fig.add_artist(plt.Line2D([0.09, 0.91], [0.921, 0.921], color="#B8D7D3",
                                      transform=self.fig.transFigure))
        self.texto(0.09, 0.049, seccion, 9, MUTED)
        self.texto(0.91, 0.049, str(numero), 9, MUTED, ha="right")

    def texto(self, x, y, texto, tam=10.2, color=TINTA, peso="normal", **opciones):
        return self.fig.text(x, y, texto, size=tam, color=color, weight=peso,
                             va="top", **opciones)

    def titulo(self, titulo):
        self.texto(0.09, self.y, titulo, 23, TINTA, "bold", linespacing=1.2)
        self.y -= 0.055 + titulo.count("\n") * 0.032

    def apartado(self, titulo):
        self.y -= 0.008
        self.texto(0.09, self.y, titulo, 13, ACENTO, "bold")
        self.y -= 0.028

    def parrafo(self, texto, url=None):
        lineas = wrap(texto, width=90)
        self.texto(0.09, self.y, "\n".join(lineas), linespacing=1.35, url=url)
        self.y -= 0.017 * len(lineas) + 0.011

    def tabla(self, columnas, posiciones, filas):
        for indice, fila in enumerate([columnas, *filas]):
            fondo = "#E1F0EE" if indice == 0 else ("#F2F6F8" if indice % 2 == 0 else "white")
            self.fig.add_artist(plt.Rectangle((0.09, self.y - 0.026), 0.82, 0.028,
                                             color=fondo, ec="none",
                                             transform=self.fig.transFigure))
            for x, valor in zip(posiciones, fila, strict=True):
                self.texto(x, self.y - 0.006, str(valor), 9,
                           peso="bold" if indice == 0 else "normal")
            self.y -= 0.029
        self.y -= 0.012

    def figura(self, ruta):
        alto = 0.221
        imagen = self.fig.add_axes([0.085, self.y - alto, 0.83, alto])
        imagen.imshow(plt.imread(ruta))
        imagen.axis("off")
        self.y -= alto + 0.010

    def guardar(self, pdf):
        if self.y < 0.075:
            raise ValueError(f"El contenido invade el pie de página ({self.y:.3f})")
        pdf.savefig(self.fig)
        plt.close(self.fig)


def decimal(valor, digitos=4, signo=False):
    return format(valor, f"{'+' if signo else ''}.{digitos}f").replace(".", ",").replace("-", "−")
