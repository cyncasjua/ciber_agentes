# Negociación multiagente ante un incidente de gestión de identidades

Segunda versión del proyecto para el bloque de Agentes Inteligentes de SVRAI. La demostración del prototipo se amplía con una comparación de cuatro políticas sobre los mismos 2.000 incidentes simulados.

## Pregunta de trabajo

¿Cómo cambia la respuesta a una alerta sobre una cuenta cuando Seguridad, Identidad y Disponibilidad tienen que acordar la medida, en comparación con una decisión tomada solo por Seguridad?

El caso de gestión de identidades permite estudiar cómo se comunican tres agentes con prioridades distintas. Seguridad quiere reducir el riesgo, Identidad tiene en cuenta el coste de restringir una cuenta legítima y Disponibilidad procura mantener el servicio operativo.

## Cómo negocian los agentes

- Los tres agentes reciben avisos sobre una cuenta ficticia. Un coordinador combina los avisos en una estimación de riesgo compartida.
- Seguridad propone una medida inicial. Cada agente puede aceptar, objetar o plantear una alternativa según sus costes. La medida se acuerda cuando los tres aceptan la misma propuesta. Si se agotan las alternativas o el límite de rondas, se monitoriza la cuenta.
- Un caso reproducible muestra cómo una propuesta de bloqueo acaba en un acuerdo para limitar la cuenta. El entorno simulado aplica la medida y comprueba su efecto en el turno siguiente.
- El programa registra los avisos, las propuestas, las objeciones, los votos y el resultado en orden cronológico.

Los agentes siguen reglas de decisión y se ejecutan dentro de un mismo simulador. Los avisos y los valores de azar del caso ilustrativo son fijos.

## Ejecutar la demostración

Con Python 3.11 o posterior, desde la raíz del repositorio.

```bash
python -m svrai.demostracion_gid
python -m unittest discover -s tests -v
```

La demostración imprime el diálogo y genera `resultados/gid/traza.csv`. Las columnas `turno`, `ronda` y `orden` permiten seguir las intervenciones y ver cómo se llegó al acuerdo.

## Qué se compara

Cada incidente se ejecuta con las cuatro políticas y los mismos avisos. Así, al comparar **A con B** o **C con D**, lo que cambia es si los agentes negocian. Al comparar **A con C** o **B con D**, lo que cambia es cómo se valora la fiabilidad de los avisos.

| Política | Quién decide | Fiabilidad de los avisos |
| --- | --- | --- |
| A | Seguridad decide directamente. | La misma para las tres fuentes. |
| B | Los tres agentes negocian y buscan unanimidad. | La misma para las tres fuentes. |
| C | Seguridad decide directamente. | Cada fuente conserva su propia fiabilidad. |
| D | Los tres agentes negocian y buscan unanimidad. | Cada fuente conserva su propia fiabilidad. |

Se registra cuánto riesgo queda en las cuentas comprometidas, qué proporción de las cuentas legítimas se restringe y cuántos mensajes y rondas requiere la decisión. La **pérdida** es el promedio del riesgo residual y del impacto sobre el servicio.

## Resultados preliminares

En la muestra simulada, pasar de A a B redujo la proporción de cuentas legítimas restringidas del **62,1 % al 10,3 %** y la pérdida media de **0,184 a 0,139**. A la vez, aumentó el riesgo residual en las cuentas comprometidas. La comparación entre C y D mostró el mismo intercambio. Los resultados dependen de los costes, los avisos y las reglas de esta simulación.

## Reproducir la comparación

```bash
python -m pip install -r requirements.txt
python -m svrai.experimento_consenso
python -m svrai.experimento_consenso --incidente 16 --config B
```

El experimento genera los CSV y las figuras en `resultados/consenso/`. `metricas.csv` resume cada política, `contrastes.csv` compara las pérdidas e `intervenciones.csv` permite reconstruir el diálogo filtrando por incidente y política. El último comando muestra un diálogo de ejemplo del lote. La demostración de GID se puede ejecutar por separado con el comando de arriba.
