"""Genera el informe de la versión final y su comparador sin conexiones externas."""
from collections import Counter

from svrai.formato_pdf import Pagina, decimal
from matplotlib import pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from svrai.comparar import visor
from svrai.estudio import DESTINO, REVISADO, ORIGINAL, ejecutar, resolver_patrones
from svrai.rutas import MEMORIAS
from svrai.simulacion_consenso import CONFIGURACIONES, GRUPOS, crear_lote


def pct(x):
    return decimal(100*x, 1) + " %"


def grafica(muestra):
    fig, ejes = plt.subplots(1, 2, figsize=(10, 3.65), layout="constrained")
    for eje, campo, titulo in zip(ejes, ("residual", "intervencion_legitimas"),
                                  ("Riesgo residual", "Legítimas restringidas")):
        codigos = GRUPOS["Específica"]
        valores = [muestra[k][campo]*100 for k in codigos]
        eje.barh(range(6), valores, color=["#879da9"]*3+["#b35b28", "#225386", "#007a76"])
        eje.set_yticks(range(6), [CONFIGURACIONES[k][0] for k in codigos])
        eje.invert_yaxis()
        eje.set_xlim(0, 100)
        eje.set_xticks([])
        eje.spines[:].set_visible(False)
        eje.set_title(titulo, weight="bold")
        for i, v in enumerate(valores):
            eje.text(v+1, i, pct(v/100), va="center")
    ruta = DESTINO/"comparativa.png"
    fig.savefig(ruta, dpi=180)
    plt.close(fig)
    return ruta


def crear_memoria():
    filas, sensibilidad, contrastes = ejecutar()
    visor()
    muestra = {r["config"]: r for r in filas if r["modelo"] == "Revisado" and r["origen"] == "Muestra"}
    original = {r["config"]: r for r in filas if r["modelo"] == "Original" and r["origen"] == "Muestra"}
    exacto = {(r["escenario"], r["config"]): r for r in sensibilidad}
    lote = crear_lote()
    previos = resolver_patrones(ORIGINAL)
    mapas = resolver_patrones(REVISADO)
    comprometidas = [c for c in lote if c.evento.comprometida]
    diferencias = sum(mapas["F"][c.avisos].accion != mapas["L"][c.avisos].accion for c in lote)
    figura = grafica(muestra)
    plt.rcParams["pdf.fonttype"] = 42
    with PdfPages(MEMORIAS/"Memoria_SVRAI.pdf", metadata={"Title": "SVRAI · Decisiones y acuerdos"}) as pdf:
        p = Pagina(1, "Pregunta y resultados principales")
        p.titulo("Cómo acuerdan tres agentes\nuna respuesta a una alerta")
        p.parrafo("SVRAI · Comunicación y protocolos de acuerdo · Versión final")
        p.apartado("Pregunta de investigación")
        p.parrafo("¿Cómo afectan el protocolo, las preferencias y la calidad de los avisos "
                  "a las decisiones y al coste de comunicación? Tres agentes defienden una "
                  "cuenta ficticia. Pueden monitorizarla, limitar sus permisos o bloquearla.")
        p.parrafo(f"Cada una de las doce políticas evalúa los mismos {len(lote)} casos. "
                  f"Hay {len(comprometidas)} cuentas comprometidas. La figura compara las "
                  "seis reglas con fiabilidad específica y el modelo revisado.")
        p.figura(figura)
        p.apartado("Qué aporta la decisión colectiva")
        p.parrafo(f"La mayoría deja un riesgo residual del {pct(muestra['J']['residual'])}. "
                  f"La aprobación lo eleva al {pct(muestra['L']['residual'])}, pero reduce "
                  f"las restricciones sobre cuentas legítimas del {pct(muestra['J']['intervencion_legitimas'])} "
                  f"al {pct(muestra['L']['intervencion_legitimas'])}.")
        p.parrafo("Con pesos sociales iguales, Disponibilidad obtiene la menor pérdida en "
                  "esta muestra con fiabilidad específica. Entre las reglas colectivas gana "
                  "aprobación. El resultado depende del criterio de evaluación y del respaldo.")
        p.guardar(pdf)

        p = Pagina(2, "Modelo de los agentes")
        p.titulo("De las señales a las preferencias")
        p.parrafo("Cada defensor mantiene una creencia sobre la cuenta, un objetivo y una "
                  "intención. Esta separación se inspira en BDI. El coordinador solicita los "
                  "avisos y distribuye las evidencias. Cada defensor estima el riesgo p "
                  "localmente. Todos comparten la evidencia y el método de inferencia.")
        p.apartado("Cómo se obtiene p")
        p.parrafo("El intento tiene probabilidad 0,50 y éxito condicional 0,60. La previa es "
                  "0,30. Suponemos independencia condicional, errores simétricos y un 15 % "
                  "de ausencia aleatoria por fuente. Las precisiones son 0,85, 0,75 y 0,55 "
                  "en el orden de la tabla. La versión común usa su media para las tres.")
        p.parrafo("Un positivo multiplica la razón previa 0,30/0,70 por q/(1 − q). Un "
                  "negativo usa la inversa y una ausencia deja la razón intacta. La razón "
                  "final x se convierte en p = x/(1 + x). Un único positivo de Seguridad "
                  "con q = 0,85 y dos ausencias da p = 0,7083.")
        p.apartado("Coste estimado de cada medida")
        p.tabla(("Agente", "Coste revisado", "Tolerancia"), (.106,.375,.764), [
            ("Seguridad", "0,80 p r + 0,20 d", "0,060"),
            ("Identidad", "0,55 p r + 0,45 (1 − p) d", "0,040"),
            ("Disponibilidad", "0,35 p r + 0,65 d", "0,050")])
        p.parrafo("r es la fracción de riesgo que queda y d el impacto sobre el servicio. "
                  "En la referencia original Identidad penaliza d en todas las cuentas. "
                  "La revisión pondera esa penalización por la probabilidad de cuenta "
                  "legítima. La pérdida de evaluación se mantiene para comparar ambos modelos.")
        p.parrafo("Cada agente propone su mínimo y acepta si el sobrecoste frente a ese "
                  "mínimo cabe en su tolerancia. Con p = 0,50, limitar cuesta a Identidad "
                  "0,55 × 0,50 × 0,35 + 0,45 × 0,50 × 0,20 = 0,14125.")
        p.guardar(pdf)

        p = Pagina(3, "Reglas e intercambios")
        p.titulo("Tres formas de llegar a un acuerdo")
        p.tabla(("Mecanismo", "Común", "Específica"), (.106,.5,.72),
                [(CONFIGURACIONES[a][0], a, b) for a,b in zip(*GRUPOS.values())])
        p.parrafo("En las tres decisiones directas solo se consulta la preferencia del rol "
                  "elegido. En las colectivas los tres expresan su preferencia. El coordinador "
                  "gestiona el turno y cada agente responde con su voto y su justificación.")
        p.apartado("Unanimidad y mayoría secuencial")
        p.parrafo("Seguridad abre. Se cuentan tres respuestas por ronda. Unanimidad exige "
                  "tres votos y mayoría al menos dos. Gana la primera opción suficiente. "
                  "Quien objeta puede proponer una mejora aún sin votar. Las alternativas "
                  "se encolan por orden de Identidad, Disponibilidad y Seguridad, sin repetir.")
        p.parrafo("Si se agota la cola o se completan tres rondas sin acuerdo se monitoriza. "
                  "Se registra ese respaldo por separado. La página 6 estudia otras salidas.")
        p.apartado("Aprobación")
        p.parrafo("Cada agente puede aprobar varias medidas. Se votan las tres en rondas "
                  "separadas. Gana la más apoyada con dos votos como mínimo. Se desempata "
                  "por menor suma de costes privados y luego por menor impacto. El umbral, "
                  "los desempates y el respaldo son elecciones de este experimento.")
        p.parrafo("La demostración permite usar procesos separados y tuberías locales. "
                  "El experimento reutiliza cada diálogo determinista por patrón y política. "
                  "El estado real solo interviene al generar los avisos y evaluar la medida.")
        p.guardar(pdf)

        p = Pagina(4, "Resultados de la muestra")
        p.titulo("Qué se mide y con qué referencia")
        p.parrafo("Monitorizar, limitar y bloquear tienen pares (r, d) de (1, 0), "
                  "(0,35, 0,20) y (0,05, 0,75). Son hipótesis sintéticas. La pérdida por "
                  "caso es (y r + d)/2, con y igual a uno si hay compromiso y cero si no.")
        cuenta = Counter(mapas["L"][c.avisos].accion for c in comprometidas)
        p.parrafo(f"En L quedan ({cuenta['monitorizar']} × 1 + {cuenta['limitar']} × 0,35 + "
                  f"{cuenta['bloquear']} × 0,05) / {len(comprometidas)} = {pct(muestra['L']['residual'])} "
                  "del riesgo inicial. Solo se incluyen comprometidas. La tasa de restricciones "
                  "usa solo legítimas. La pérdida y el impacto promedian todas las cuentas.")
        p.tabla(("Pol.", "Pérdida", "Residual", "Restringidas", "Impacto", "Bloqueos"),
                (.106,.2,.34,.49,.665,.79), [
            (k, decimal(r["perdida"]), pct(r["residual"]), pct(r["intervencion_legitimas"]),
             decimal(r["impacto"]), pct(r["bloquear"])) for k,r in muestra.items()])
        p.parrafo("Las tres decisiones directas delimitan un intervalo observado por métrica. "
                  "En la columna específica, el residual de D supera el de los tres agentes. "
                  "El veto puede activar el respaldo incluso si todos prefieren intervenir. "
                  "El archivo referencias.csv comprueba cada intervalo en ambos grupos.")
        p.guardar(pdf)

        p = Pagina(5, "Comunicación y comparación con el modelo inicial")
        p.titulo("Qué cuesta ponerse de acuerdo")
        p.parrafo("Cada consulta implica dos envíos de aplicación, petición y respuesta. "
                  "Se excluye el control de procesos. Una entrada narrativa puede resumir "
                  "varios envíos. Se cuentan los intercambios por decisión lógica, sin medir "
                  "bytes ni tiempo de red. Las columnas 3/3 y 2/3 cuentan acuerdos finales.")
        p.tabla(("Pol.", "3/3", "2/3", "Respaldo", "Rondas", "Entradas", "Envíos"),
                (.105,.185,.30,.41,.55,.67,.8), [
            (k, pct(r["unanime"]), pct(r["dos_votos"]), pct(r["respaldo"]),
             decimal(r["rondas"],2), decimal(r["entradas"],2), decimal(r["envios"],2))
            for k,r in muestra.items() if r["rondas"]])
        p.parrafo("Una decisión directa requiere tres consultas de avisos y una de preferencia "
                  "(8 envíos). Aprobación añade dos preferencias y nueve consultas de voto "
                  "hasta completar 30 envíos. Su agenda fija permite evitar el cierre anticipado.")
        p.apartado("Efecto de modificar solo el objetivo de Identidad")
        p.tabla(("Pol.", "Pérdida antes", "Ahora", "Bloqueo antes", "Ahora"),
                (.106,.205,.415,.56,.779), [
            (k, decimal(original[k]["perdida"]), decimal(muestra[k]["perdida"]),
             pct(original[k]["bloquear"]), pct(muestra[k]["bloquear"])) for k in "FDJL"])
        p.parrafo(f"En la referencia original Identidad y aprobación elegían lo mismo en "
                  f"todos los patrones. Con fiabilidad específica ahora divergen en {diferencias} "
                  "cuentas. Un riesgo alto reduce el coste que Identidad atribuye a restringir "
                  "una cuenta legítima y permite que apoye el bloqueo junto con Seguridad.")
        p.guardar(pdf)

        p = Pagina(6, "Sensibilidad exacta")
        p.titulo("Qué cambia al modificar una regla")
        p.parrafo("Se varía un factor por vez. Valores exactos con fiabilidad específica, "
                  "ponderando los 27 patrones en cuentas legítimas y comprometidas.")
        p.apartado("Tras fracasar la unanimidad")
        p.tabla(("Respaldo", "Pérdida", "Residual", "Legítimas restringidas"),
                (.106,.329,.477,.63), [
            (nombre, decimal(r["perdida"]), pct(r["residual"]), pct(r["intervencion_legitimas"]))
            for nombre,clave in [("Monitorizar","Revisado"),("Limitar","Respaldo limitar"),
                                 ("Mayoría","Respaldo mayoría"),("Riesgo","Respaldo riesgo")]
            for r in [exacto[clave,"D"]]])
        p.parrafo("Mayoría usa la primera opción con dos votos o monitoriza si falta. "
                  "Riesgo minimiza p r + d. El desacuerdo sigue registrado.")
        p.apartado("Pérdida por protocolo")
        p.tabla(("Escenario", "Unanimidad", "Mayoría", "Aprobación"), (.106,.455,.62,.75), [
            (n, *(decimal(exacto[n,k]["perdida"]) for k in "DJL"))
            for n,k0 in exacto if k0 == "D" and n != "Original" and not n.startswith("Respaldo")])
        p.guardar(pdf)

        p = Pagina(7, "Interpretación y límites")
        p.titulo("¿Importa quién propone primero?")
        p.parrafo(f"Si abre Disponibilidad, la mayoría cambia de medida con probabilidad "
                  f"{pct(exacto['Abre Disponibilidad','J']['cambio_accion'])} frente a la "
                  "apertura de Seguridad. La aprobación consulta todas las medidas. Cambiar "
                  "el iniciador deja intacta su decisión porque no hay una primera oferta vinculante.")
        p.parrafo("Al variar la prevalencia o la precisión se recalculan tanto las creencias "
                  "como la probabilidad de cada patrón. Las precisiones baja y alta son "
                  "(0,75, 0,65, 0,50) y (0,95, 0,85, 0,65). Los parámetros completos están "
                  "en parametros.csv. Las variantes son exploratorias y pueden interactuar.")
        p.apartado("Diferencias de pérdida por cuenta")
        p.tabla(("Par", "Media", "IC individual del 95 %", "Exacta"), (.106,.26,.43,.76), [
            (r["contraste"], decimal(r["delta"]), f"{decimal(r['ic_inf'])} a {decimal(r['ic_sup'])}",
             decimal(r["exacto"])) for r in contrastes if r["contraste"] in
            ("L − D","L − J","L − F","L − H","J − D")])
        p.parrafo("Se resta la segunda política a la primera para el mismo incidente. Una "
                  "media negativa favorece a la primera. El intervalo usa la media más y "
                  "menos 1,96 errores estándar de las diferencias. Los 30 intervalos son "
                  "individuales y reflejan solo incertidumbre de simulación.")
        p.apartado("Alcance")
        p.parrafo("El criterio social pondera por igual seguridad y servicio. Las preferencias "
                  "son fijas, los agentes informan con sinceridad y las señales son independientes "
                  "dado el estado. La muestra sirve para comparar mecanismos bajo estos supuestos. "
                  "La eficacia de las medidas carece de calibración empírica.")
        p.guardar(pdf)

        p = Pagina(8, "Limitaciones y líneas de trabajo futuro")
        p.titulo("¿Qué falta por comprobar?")
        p.parrafo("Los 17 escenarios permiten estudiar cómo cambia la decisión al variar "
                  "los supuestos. Queda por comprobar si los resultados se mantienen fuera "
                  "del simulador. Se proponen cinco ampliaciones para trabajos posteriores.")
        p.apartado("1. Validar los resultados con datos reales")
        p.parrafo("Las cuentas y los avisos son ficticios. El primer paso sería contrastar "
                  "el modelo con alertas históricas anonimizadas cuyo desenlace se conozca. "
                  "Así se podría medir si la frecuencia de compromisos y las discrepancias "
                  "entre fuentes se parecen a las de la simulación.")
        p.apartado("2. Calibrar los parámetros")
        p.parrafo("El 35 % de riesgo residual al limitar es un supuesto del modelo. Se "
                  "podrían estimar la eficacia de las medidas y el coste de interrumpir "
                  "el servicio con registros operativos y criterios de expertos. Conviene "
                  "reservar casos independientes para evaluar los valores elegidos.")
        p.apartado("3. Permitir que los agentes aprendan")
        p.parrafo("Los agentes mantienen reglas fijas. Podrían actualizar la fiabilidad "
                  "que atribuyen a cada fuente al conocer el desenlace de incidentes previos. "
                  "Una prueba sería reducir la precisión de una fuente a mitad de una serie "
                  "y medir cuánto tardan en ajustar sus estimaciones.")
        p.apartado("4. Ampliar los tipos de incidente")
        p.parrafo("El estudio principal se centra en el posible compromiso de una cuenta. "
                  "Se podría repetir con errores de asignación de permisos y comparar "
                  "cuentas ordinarias con cuentas esenciales para el servicio. ¿Cambiaría "
                  "el protocolo preferido si bloquear interrumpiera una tarea crítica?")
        p.apartado("5. Estudiar la confianza entre agentes")
        p.parrafo("Una fuente puede equivocarse aunque el agente transmita fielmente su "
                  "aviso. Se podría simular que un agente oculta o altera algunos informes "
                  "y medir qué protocolo conserva mejor sus resultados y cuántos "
                  "desacuerdos adicionales aparecen.")
        p.guardar(pdf)

        p = Pagina(9, "Demostración, reproducción y referencias")
        p.titulo("Cómo comprobar los resultados")
        p.parrafo("Abre comparador.html y elige fiabilidad común. Los tres botones reproducen "
                  "situaciones distintas. Despliega cada diálogo antes de revelar la verdad.")
        p.tabla(("Caso", "Modelo", "Unanimidad", "Mayoría", "Aprobación"),
                (.106,.2,.39,.57,.735), [
            (str(i), nombre, *(d[k][lote[i-1].avisos].accion for k in "BIK"))
            for i in (2,7,33) for nombre,d in [("Original", previos), ("Revisado", mapas)]])
        p.parrafo("En el caso 2 la mayoría acepta limitar antes de descubrir tres votos por "
                  "monitorizar. En el 7 original el coste agregado desempata. En el 33 revisado "
                  "Seguridad e Identidad respaldan bloquear. Disponibilidad lo impide bajo "
                  "unanimidad y se termina monitorizando.")
        p.apartado("Reproducción desde version_final")
        p.parrafo("Python 3.11 o posterior. Instala requirements.txt y ejecuta python -m "
                  "svrai.memoria para reconstruir el estudio y su visor. La semilla es 2026. "
                  "python -m unittest descubre las pruebas. El README explica la demostración.")
        p.apartado("Fuentes y decisiones de diseño")
        p.parrafo("Jennings y colaboradores (2001). Automated Negotiation: Prospects, "
                  "Methods and Challenges. Marco de negociación entre agentes.",
                  url="https://jmvidal.cse.sc.edu/library/jennings01a.pdf")
        p.parrafo("Brams y Fishburn (1978). Approval Voting. Base de la aprobación múltiple.",
                  url="https://doi.org/10.2307/1955105")
        p.parrafo("Rao y Georgeff (1995). BDI Agents: From Theory to Practice. "
                  "Inspiración para la separación entre creencias, objetivos e intenciones.",
                  url="https://cdn.aaai.org/ICMAS/1995/ICMAS95-042.pdf")
        p.guardar(pdf)


if __name__ == "__main__":
    crear_memoria()
