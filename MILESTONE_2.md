# Hito 2 · Guía de supervivencia del veinteañero

Partimos de las mismas 11 normas del BOE, 2.315 fragmentos y 30 preguntas del Hito 1. Para buscar por significado usamos `intfloat/multilingual-e5-base` con los prefijos `query:` y `passage:`. El límite es de 512 tokens, el fragmento más largo tiene 499 y el truncamiento es del **0 %**. Guardamos los vectores en Chroma con distancia coseno. Qwen3 8B (`qwen3:8b`, temperatura 0) recibe los cinco primeros fragmentos de Chroma con el identificador de su documento. Le pedimos que responda en el idioma de la pregunta, cite sus fuentes y diga que no encuentra la respuesta si falta evidencia.

| Recuperación por documento (30 preguntas) | Recall@5 | Recall@10 | MRR |
|---|---:|---:|---:|
| TF-IDF + coseno | 0,5667 | 0,6667 | 0,3459 |
| BM25 | 0,4667 | 0,6667 | 0,3608 |
| E5 + coseno exacto sobre los vectores de Chroma | **0,6667** | **0,8667** | **0,5600** |

Agrupamos por documento antes de calcular Recall@K y usamos el ranking completo para MRR. La recuperación densa encuentra el documento esperado en el top 10 en 26 de 30 preguntas, frente a 20 de 30 con cada baseline. Entre los cinco **fragmentos** que recibe el generador, el documento esperado aparece en 20 de 30 casos con Chroma y en 14 de 30 con TF-IDF. Tomamos el MRR como medida principal: el denso sube el puesto del documento esperado en 19 preguntas y lo baja en 5 frente a cada baseline (test de signos, p = 0,013 tras corregir por las dos comparaciones; 0,053 con la corrección de Holm sobre las ocho pruebas de recuperación). Las mejoras de Recall van en la misma dirección, pero podrían deberse al azar. Con las preguntas originales del LLM, anteriores a la revisión del Hito 1, el denso también ordena mejor (MRR 0,5547 frente a 0,4687 de BM25; p = 0,027 sin corregir), así que su ventaja no depende de esa revisión.

| Generación en español | TF-IDF + Qwen | Chroma + Qwen |
|---|---:|---:|
| Corrección global según el juez | 18/30 | 21/30 |
| Correcta y, además, fiel al contexto | 14/30 | 12/30 |
| Fidelidad entre respuestas emitidas¹ | 16/26 | 14/30 |
| Relevancia según cada una de las dos personas² | 10/10 | 19/20 |
| Todas las citas aparecen en el contexto¹ | 26/26 | 29/30 |
| Abstención correcta en preguntas sin respuesta | 13/16 | 13/16 |
| Abstención falsa en preguntas con respuesta | 4/30 | 0/30 |
| Idioma esperado / mediana · p90 de tiempo | 46/46 · 1,31 s · 4,32 s | 46/46 · 1,44 s · 3,02 s |

¹ Preguntas españolas con respuesta, excluidas las abstenciones limpias. Guardamos 124 respuestas y 272 juicios. En inglés el sistema denso acertó el idioma en 29/32. Dos compañeras valoraron 30 respuestas de forma independiente para contrastar al juez Llama 3.1 8B. ² En esa muestra de 30 respuestas, que incluye preguntas sin respuesta y en inglés, el juez marcó como no relevantes 7 respuestas que las dos personas consideraban relevantes, y ninguna al revés (McNemar, p = 0,016), así que no usamos su veredicto de relevancia. La fila «correcta y fiel» hereda los errores del juez de fidelidad: de 7 respuestas que consideró correctas pero no fieles, las personas solo confirmaron 2. Ninguna diferencia de generación entre los dos sistemas es significativa (McNemar, p ≥ 0,12).

**Ejemplos.** En q001, el denso acierta con «podrías obtener el permiso de conducción de la clase A1» y cita el artículo 4. En q010 hay un fallo combinado: no recupera el artículo esperado y responde «desde que se le notifique a la empresa», citando el 67, y además añade la frase de abstención. En q025 falla la generación: recupera el artículo 19 y explica que la Administración puede restringir las visitas, pero cita el artículo 7, que no recibió. Para el siguiente hito queremos mejorar la abstención y comprobar si cada cita respalda la respuesta.

**Reproducción.** Con el entorno del [README](README.md), ejecuta [`hito_2.ipynb`](hito_2.ipynb). El notebook construye el índice si hace falta y recalcula las métricas de generación con las respuestas y juicios publicados, sin clave de UC3M. El README explica cómo generar resultados nuevos en una carpeta separada.

**Uso de IA.** Usamos ChatGPT para los borradores de preguntas del Hito 1 y, junto con Claude, como apoyo con el código y el análisis del Hito 2. También la usamos para revisar la reproducción. Qwen genera las respuestas y Llama emite los juicios automáticos.
