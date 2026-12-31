# MILESTONE 3 — Sugerencia de temas relacionados

**Guía de supervivencia del veinteañero | PLN — Máster en Inteligencia Artificial Aplicada (UC3M)**

## Qué hemos hecho

Añadimos al RAG del Hito 2 un recomendador de hasta tres preguntas en español e inglés, manteniendo las respuestas originales. Sobre 1.395 documentos y 2.315 fragmentos realizamos 112 ejecuciones de modelado de tópicos (LDA, BERTopic, K-means y referencias) y seleccionamos BERTopic. Generamos un banco a partir de 300 artículos separados de desarrollo y prueba: 298 preguntas superaron el filtro y, tras 596 intentos de certificación bilingüe, conservamos 289 (165 ES y 124 EN).

## Resultados

| Métrica | LDA | BERTopic |
|---|---:|---:|
| NPMI (media de 3 semillas) | 0,262 | **0,386** |
| Diversidad | **0,736** | 0,721 |
| Estabilidad | 0,412 | **0,796** |
| Intrusión (acierto combinado IA) | 75,0 % | **98,1 %** |

Evaluamos tres recomendadores sobre 92 consultas. Dos evaluadoras de IA anotaron a ciegas 799 ítems distintos. Una sugerencia útil debe ser relacionada, útil y distinta según ambas.

| Utilidad por consulta respondible | ES | EN |
|---|---:|---:|
| Tópicos | 1,1 % | 2,2 % |
| Vecinos del buscador | **26,7 %** | **28,9 %** |
| Aleatorio | 2,2 % | 3,3 % |

En la comparación principal pareada (30 consultas ES), la diferencia Tópicos − Vecinos es −25,6 puntos porcentuales (IC bootstrap 95 %: [−36,7; −14,4]; test de signos bilateral: p = 0,000275). Los vecinos resultan más útiles pese a la calidad del modelado de tópicos. El RAG denso conserva sus 21/30 respuestas correctas y 13/16 abstenciones correctas del Hito 2.

## Problemas y decisiones de diseño

BERTopic deja 170 artículos sin tópico y el banco presenta cobertura desigual. Buscar diversidad fuera del tópico principal puede alejar las sugerencias de la intención del usuario. La revisión adicional con IA de 40 preguntas certificadas consideró correctas 22 respuestas y suficientemente sustentadas 19 según los pasajes facilitados. Mantenemos el banco y la configuración sin ajustes posteriores a la prueba. El notebook se ha ejecutado también en modo `guardado`, leyendo los resultados previos sin repetir la generación.

## Siguiente paso

Integrar el sistema final, preparar el informe y la presentación. Como trabajo futuro, proponemos revisar una muestra con evaluadores humanos y evaluar una estrategia híbrida de relevancia y diversidad en un conjunto nuevo.

## Uso de IA generativa

Utilizamos Qwen para generación, traducción y etiquetas; Gemma como crítico y Llama 3.1 como juez. ChatGPT apoyó la revisión de código, la redacción, las pruebas de interpretabilidad y la evaluación ciega en dos instancias separadas, además de la revisión del banco. Las valoraciones no son humanas y pueden compartir sesgos. Las métricas se calcularon programáticamente a partir de los registros guardados.
