# Decisiones y acuerdos ante una alerta de identidad

**SVRAI · Versión final** · [Memoria](docs/Memoria_SVRAI.pdf) · [Comparador](docs/comparador.html) · [Guía de archivos](#guía-de-archivos) · [Reproducción](#reproducción)

¿Qué cambia cuando tres agentes tienen que acordar cómo responder a una alerta? Seguridad quiere contener la amenaza, Identidad intenta evitar restricciones injustificadas y Disponibilidad procura mantener el servicio. Los tres pueden proponer **monitorizar, limitar permisos o bloquear la cuenta**.

El estudio compara seis formas de decidir y dos formas de valorar los avisos sobre las mismas 2.000 cuentas ficticias. En total se evalúan **12 configuraciones y 24.000 decisiones**.

## Por dónde empezar

| Si quieres… | Abre… |
| --- | --- |
| Entender el proyecto | [Memoria de 9 páginas](docs/Memoria_SVRAI.pdf). Las páginas 1–3 explican el modelo y los protocolos, 4–5 los resultados, 6–8 la sensibilidad y las limitaciones, y 9 la demostración y las fuentes. |
| Ver cómo votan los agentes | [Comparador interactivo](docs/comparador.html). Extrae el ZIP y abre el HTML en un navegador. Funciona sin conexión y sin instalar Python. |
| Consultar las cifras | [Tabla de resultados](#resultados-con-fiabilidad-específica) y [métricas completas](resultados/estudio/metricas.csv). |
| Ver qué permisos conserva una cuenta | [Animación de gestión de identidades (GID)](resultados/gid/demostracion.gif). |

### Demostración en un minuto

En el comparador, selecciona **Revisado** y cambia la fiabilidad a **Común**. Elige un caso, despliega los diálogos de las tres columnas y pulsa «Revelar el estado real de la cuenta» después de comparar las decisiones.

- **Caso 2.** La mayoría acepta limitar con dos votos. La aprobación descubre que los tres aceptarían monitorizar.
- **Caso 7.** Cambia a **Original** para ver un empate. Limitar gana por menor coste total. Vuelve a **Revisado** y observa el voto de Identidad.
- **Caso 33.** La unanimidad acaba monitorizando por desacuerdo. Al pasar de Original a Revisado, mayoría y aprobación cambian de limitar a bloquear.

## Cómo se toman las decisiones

Todos los mecanismos usan los tres informes. En una decisión individual, un solo agente elige la medida que considera menos costosa. En una decisión colectiva, cada agente vota según el coste adicional que está dispuesto a aceptar frente a su medida favorita.

- **Unanimidad.** Seguridad abre la negociación. Se necesitan tres votos favorables. Los agentes que objetan pueden proponer otra medida.
- **Mayoría secuencial.** Sigue el mismo procedimiento y acepta la primera propuesta que obtiene al menos dos votos.
- **Aprobación.** Se votan las tres medidas y gana la más apoyada con un mínimo de dos votos. Los empates se resuelven por menor suma de costes y después por menor impacto operativo.

Si se agotan las alternativas sin acuerdo, la regla base es monitorizar. El análisis de sensibilidad también estudia otras salidas cuando falla la unanimidad.

### Cómo interpretar las letras de los CSV

La columna `config` identifica el mecanismo y la fiabilidad atribuida a los avisos. Con **fiabilidad común** se asigna a todas las fuentes la precisión media del 71,67 %. Con **fiabilidad específica** se usa el 85 % para Seguridad, el 75 % para Identidad y el 55 % para Disponibilidad.

| Decisión | Precisión común | Precisión por fuente |
| --- | --- | --- |
| Seguridad | A | C |
| Identidad | E | F |
| Disponibilidad | G | H |
| Unanimidad | B | D |
| Mayoría secuencial | I | J |
| Aprobación | K | L |

El campo `modelo` distingue dos reglas de Identidad. En **Original**, considera el impacto de restringir cualquier cuenta. En **Revisado**, pondera ese impacto por la probabilidad de que la cuenta sea legítima. Las dos variantes usan el mismo criterio para evaluar el resultado. La página 5 de la memoria compara ambas.

## Resultados con fiabilidad específica

Estos valores corresponden a `modelo = Revisado` y `origen = Muestra`. El **residual** mide la fracción de riesgo que queda en las 615 cuentas comprometidas. Las **restricciones** indican qué porcentaje de las 1.385 legítimas se limitó o bloqueó. La **pérdida** promedia el daño efectivo y el impacto operativo con igual peso sobre el conjunto de cuentas. Una solicitud y su respuesta suman dos **envíos**.

| Mecanismo | Residual | Restricciones | Pérdida | Envíos por caso |
| --- | ---: | ---: | ---: | ---: |
| Seguridad | 15,1 % | 45,4 % | 0,1672 | 8 |
| Identidad | 23,9 % | 24,1 % | 0,1450 | 8 |
| Disponibilidad | 59,7 % | 6,3 % | 0,1152 | 8 |
| Unanimidad | 81,3 % | 12,3 % | 0,1423 | 21,92 |
| Mayoría | 18,5 % | 37,5 % | 0,1566 | 18,58 |
| Aprobación | 29,8 % | 18,6 % | 0,1357 | 30 |

![Resultados de la muestra](resultados/estudio/comparativa.png)

Entre los protocolos colectivos, aprobación obtiene la menor pérdida media, mayoría deja menos riesgo residual y unanimidad restringe menos cuentas legítimas. Disponibilidad consigue la menor pérdida entre los seis mecanismos. Los resultados dependen de los costes, las preferencias y la medida de respaldo del simulador.

## Guía de archivos

Todas las rutas parten de `version_final/`. En `docs/` están la [memoria](docs/Memoria_SVRAI.pdf) y el [comparador listo para abrir](docs/comparador.html). En `resultados/estudio/` se guardan las tablas del experimento y en `resultados/gid/` un ejemplo independiente de aplicación de permisos.

### Estudio principal · `resultados/estudio/`

| Archivo | Qué contiene y cómo consultarlo |
| --- | --- |
| [eventos.csv](resultados/estudio/eventos.csv) | Una fila por incidente. Incluye la cuenta, el evento, el estado real y los tres avisos. |
| [decisiones.csv](resultados/estudio/decisiones.csv) | Una fila por incidente y configuración del modelo revisado. Incluye riesgo estimado, acción, tipo de resolución, rondas, envíos y pérdida. |
| [dialogos.csv](resultados/estudio/dialogos.csv) | Propuestas, votos, costes y justificaciones del modelo revisado. Cada diálogo se guarda una vez por combinación de `config` y `avisos`. |
| [metricas.csv](resultados/estudio/metricas.csv) | Resultados agregados por `modelo`, `config` y `origen`. **Muestra** usa las 2.000 cuentas. **Exacto** pondera los 27 patrones de avisos y los dos estados reales según su probabilidad. |
| [comparativa.png](resultados/estudio/comparativa.png) | Gráfica de riesgo residual y restricciones sobre cuentas legítimas que aparece en este README. |
| [referencias.csv](resultados/estudio/referencias.csv) | Mínimo y máximo de las tres decisiones individuales por métrica. `dentro` indica si el protocolo cae en ese intervalo. |
| [contrastes.csv](resultados/estudio/contrastes.csv) | 30 comparaciones emparejadas de pérdida del modelo revisado. Un `delta` negativo favorece a la primera política del par. `ic_inf` e `ic_sup` delimitan el intervalo individual del 95 %. |
| [parametros.csv](resultados/estudio/parametros.csv) | Valores utilizados en los 17 escenarios, incluidos Original y Revisado. |
| [sensibilidad.csv](resultados/estudio/sensibilidad.csv) | Resultados exactos por `escenario` y `config`. `cambio_accion` mide la probabilidad de elegir otra acción frente al revisado con los mismos avisos, ponderada según el escenario evaluado. |

#### Cómo reconstruir el caso 2 en los CSV

1. En `eventos.csv`, busca `incidente = 2`. La cuenta era legítima y sus avisos fueron `010`.
2. En `decisiones.csv`, filtra por ese incidente. Compara `I` (mayoría) y `K` (aprobación). La primera limitó la cuenta y la segunda la monitorizó.
3. En `dialogos.csv`, filtra por `avisos = 010` y por una de esas dos configuraciones. Ordena por `orden` para leer el diálogo. Los incidentes con los mismos avisos comparten la misma secuencia para cada configuración.

Al importar los CSV en una hoja de cálculo, usa UTF-8, separador de coma y punto decimal. Importa `avisos` como **texto** para conservar los ceros iniciales. Las posiciones corresponden a Seguridad, Identidad y Disponibilidad. `1` significa positivo, `0` negativo y `?` ausente.

### Demostración de permisos · `resultados/gid/`

La demostración usa una cuenta ficticia con avisos fijos y el modelo Original con unanimidad y fiabilidad común (B). Muestra cómo se aplica la medida de limitar y qué operaciones siguen disponibles.

| Archivo | Qué permite comprobar |
| --- | --- |
| [demostracion.gif](resultados/gid/demostracion.gif) | Animación del ejemplo, lista para ver sin ejecutar el programa. |
| [traza.csv](resultados/gid/traza.csv) | Diálogo, aplicación de la medida y verificación en el turno siguiente. |
| [intercambios.csv](resultados/gid/intercambios.csv) | Solicitudes y respuestas entre el coordinador y los defensores. Los identificadores de proceso cambian al ejecutar la demostración. |
| [accesos.csv](resultados/gid/accesos.csv) | Permisos de consulta y modificación antes de limitar la cuenta y durante el seguimiento. |

### Código y pruebas

| Archivos | Responsabilidad |
| --- | --- |
| [configuracion.py](svrai/configuracion.py) y [agentes.py](svrai/agentes.py) | Parámetros, actualización del riesgo mediante Bayes, costes individuales y votos. |
| [negociacion.py](svrai/negociacion.py) y [simulacion_consenso.py](svrai/simulacion_consenso.py) | Mensajes, procesos, generación de incidentes y reglas de acuerdo. |
| [estudio.py](svrai/estudio.py) y [rutas.py](svrai/rutas.py) | Ejecución de escenarios, métricas, contrastes, rutas y escritura de tablas. |
| [comparar.py](svrai/comparar.py) y [visor.html](svrai/visor.html) | Comparación por consola y plantilla del visor. Para consultar los datos abre [docs/comparador.html](docs/comparador.html). |
| [memoria.py](svrai/memoria.py) y [formato_pdf.py](svrai/formato_pdf.py) | Generación de la memoria, la gráfica y el formato de las páginas. |
| [demostracion_gid.py](svrai/demostracion_gid.py) | Ejecución de la demostración y comprobación de permisos. |
| [test_consenso.py](tests/test_consenso.py) y [test_protocolos.py](tests/test_protocolos.py) | Comprobaciones de los avisos, las preferencias, los votos y los desempates. |
| [test_estudio.py](tests/test_estudio.py) y [test_demostracion_gid.py](tests/test_demostracion_gid.py) | Comprobaciones de métricas, escenarios, exportaciones, procesos y permisos. |

Los archivos `__init__.py` identifican los paquetes Python. [requirements.txt](requirements.txt) declara la dependencia para generar la memoria y `.gitignore` excluye cachés y entornos locales.

## Reproducción

Abre una terminal en `version_final/`, donde se encuentra este README. Usa **Python 3.11 o posterior**. Para consultar el PDF, el comparador o la animación basta con abrir los archivos.

| Objetivo | Comando |
| --- | --- |
| Ejecutar las pruebas | `python -m unittest -v` |
| Regenerar solo los CSV del estudio | `python -m svrai.estudio` |
| Comparar el caso 33 con tres procesos | `python -m svrai.comparar --incidente 33 --fuente Común --procesos` |
| Ver el empate del caso 7 original | `python -m svrai.comparar --incidente 7 --fuente Común --escenario Original` |
| Regenerar solo el comparador HTML | `python -m svrai.comparar --visor` |
| Regenerar las tres tablas de permisos y diálogo GID | `python -m svrai.demostracion_gid --procesos` |

Para regenerar **la memoria, la gráfica, el comparador y las tablas del estudio** instala Matplotlib y ejecuta el generador. La semilla es 2026.

```bash
python -m pip install -r requirements.txt
python -m svrai.memoria
```
