# Negociación multiagente ante un incidente de gestión de identidades

Prototipo inicial para el bloque de Agentes Inteligentes de SVRAI.

## Pregunta de trabajo

¿Cómo cambia la respuesta a una alerta sobre una cuenta cuando Seguridad, Identidad y Disponibilidad tienen que acordar la medida, en comparación con una decisión tomada solo por Seguridad?

El caso de gestión de identidades permite estudiar cómo se comunican tres agentes con prioridades distintas. Seguridad quiere reducir el riesgo, Identidad tiene en cuenta el coste de restringir una cuenta legítima y Disponibilidad procura mantener el servicio operativo.

## Qué incluye el prototipo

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

## Evaluación propuesta

El siguiente paso es comparar la decisión directa y la negociación sobre un mismo conjunto de casos simulados. Se mediría cuánto riesgo queda tras intervenir, cuántas cuentas legítimas se restringen y cuántas rondas y mensajes requiere llegar a un acuerdo. También se plantea comparar qué ocurre cuando todos los avisos se tratan como igual de fiables y cuando se da más peso a las fuentes más precisas.
