# Hito 2 · Guía de supervivencia del veinteañero

En este hito montamos el sistema RAG completo sobre la colección del Hito 1: 1.395 documentos del BOE, 2.315 fragmentos y las mismas 30 consultas revisadas. Cada fragmento se convierte en un embedding con `intfloat/multilingual-e5-base` y se guarda en una base de datos vectorial Chroma. Para responder, recuperamos los 5 fragmentos más parecidos a la pregunta y se los damos a Qwen3 8B (`qwen3:8b`), un LLM de pesos abiertos. Cada fragmento lleva el identificador de su documento. Las instrucciones le piden responder solo con esos textos, citar los identificadores de los documentos, responder en el idioma de la pregunta y usar una frase fija cuando no encuentre la respuesta.

**Decisiones.** Elegimos e5 porque es abierto, multilingüe y funciona en CPU. Exige los prefijos `query: ` y `passage: `. Su `max_seq_length` es de 512 tokens. Contamos los tokens de cada fragmento con su propio tokenizador: ningún fragmento se trunca (0 %; máximo de 499 tokens). Chroma usa un índice HNSW con distancia coseno. HNSW es una búsqueda aproximada, así que para las métricas calculamos el ranking completo de forma exacta con los mismos embeddings; coincide con Chroma en los diez primeros fragmentos de las 30 consultas. Usamos k = 5 fragmentos de contexto. El generador usa temperatura 0, semilla 42, un contexto de 8.192 tokens y `think=False`. Los vectores tienen 768 dimensiones y están normalizados. Un LLM juez distinto, Llama 3.1 8B, valora la fidelidad al contexto, la relevancia respecto a la pregunta y la corrección frente al fragmento de origen. Usa temperatura 0, una llamada por criterio y salida JSON con justificación y veredicto binario. No presuponemos que sea más potente que el generador. Para comparar con el Hito 1, TF-IDF, BM25 y las métricas están en `buscadores_hito1.py` sin cambios de lógica, y el notebook comprueba que se reproducen las métricas publicadas.

| Método | Preguntas | Recall@5 | Recall@10 | MRR | Doc. 5 frag. |
|---|---|---:|---:|---:|---:|
| TF-IDF + coseno (Hito 1) | revisadas | 0,5667 | 0,6667 | 0,3459 | 0,4667 |
| BM25 (Hito 1) | revisadas | 0,4667 | 0,6667 | 0,3608 | 0,4333 |
| Embeddings e5 + Chroma | revisadas | 0,6667 | 0,8667 | 0,5600 | 0,6667 |
| TF-IDF + coseno (Hito 1) | originales del LLM | 0,5667 | 0,6333 | 0,4174 | 0,5000 |
| BM25 (Hito 1) | originales del LLM | 0,6667 | 0,7333 | 0,4687 | 0,6333 |
| Embeddings e5 + Chroma | originales del LLM | 0,7333 | 0,9333 | 0,5547 | 0,7000 |

La recuperación densa mejora las tres métricas. De los 9 fallos compartidos del Hito 1 deja 7 en el top 10. En q025 (visitas a domicilio) y q030 (alérgenos) pasa a poner el documento correcto en primer lugar, y en q024 («embajada» frente a «misiones diplomáticas») lo sube del puesto 37 al 3. Siguen fuera q009 (puesto 15) y q012 («muere» frente a «fallecimiento», puesto 24). Empeora en q017 (carnet internacional, puesto 32) y q028 (puesto 11), que algún método del Hito 1 acertaba. Como en el Hito 1 revisamos la redacción de las preguntas después de evaluar, repetimos la evaluación con las preguntas originales del LLM. La ventaja del buscador denso se mantiene, así que no se explica únicamente por la revisión. La revisión no afecta igual a los tres métodos. A TF-IDF apenas le cambia (mismo Recall@5, Recall@10 algo mejor). BM25 baja en las tres métricas, lo que es compatible con su dependencia de la coincidencia literal. El denso pierde Recall y mantiene el MRR. La columna «Doc. 5 frag.» indica si el documento relevante está entre los 5 fragmentos que recibe el LLM: es lo que de verdad ve el generador. Con las 30 consultas traducidas al inglés con el mismo registro coloquial, el buscador denso obtiene Recall@5 de 0,7333, Recall@10 de 0,8333 y MRR de 0,4899, frente a 0,6667, 0,8667 y 0,5600 en español. Mejora el puesto en 11 consultas y lo empeora en 13, así que la recuperación funciona en inglés de forma parecida, sin ventaja clara en ninguno de los dos idiomas.

## Requisitos funcionales y resultados

Comparamos TF-IDF + LLM y Denso + LLM con el mismo generador, instrucciones y número de fragmentos. Ejecutamos 46 preguntas en español por sistema (30 con respuesta y 16 sin respuesta) y 32 en inglés con el sistema denso (30 traducciones y 2 sin respuesta): 124 respuestas en total. Las preguntas sin respuesta incluyen temas cuyas normas no están en el corpus y datos concretos que no aparecen en él. La revisión de los cinco fragmentos más cercanos ayuda a comprobar la ausencia de evidencia, aunque no demuestra exhaustivamente que no exista otro pasaje pertinente.

| Requisito | Conjunto de prueba | Medida |
|---|---|---|
| R1. Responder correctamente, con fidelidad y relevancia | Respuestas sin abstención limpia; corrección global sobre preguntas con respuesta | Veredictos del LLM juez y corrección global incluyendo abstenciones falsas como errores |
| R2. Citar los documentos | Respuestas sin abstención limpia | Presencia, validez, pertenencia al contexto y cita al documento relevante |
| R3. No responder sin evidencia | Preguntas con y sin respuesta | Abstención limpia correcta, abstención falsa, abstención mixta y cobertura |
| R4. Responder en el idioma de la pregunta | Todas las respuestas | Idioma detectado con `langdetect` |
| R5. Tiempo de respuesta | Todas las respuestas; comparación homogénea en español | Mediana y percentil 90 de búsqueda más generación |

### R1 y R2. Calidad de las respuestas y citas

| Medida | TF-IDF + LLM (ES, con respuesta) | Denso + LLM (ES, con respuesta) |
|---|---:|---:|
| Fidelidad | 16/26 (61,5 %) | 14/30 (46,7 %) |
| Relevancia | 15/26 (57,7 %) | 18/30 (60,0 %) |
| Corrección entre respuestas sin abstención limpia | 18/26 (69,2 %) | 21/30 (70,0 %) |
| Corrección global | 18/30 (60,0 %) | 21/30 (70,0 %) |
| Con alguna cita | 26/26 (100 %) | 30/30 (100 %) |
| Todas las citas recuperadas | 26/26 (100 %) | 29/30 (96,7 %) |
| Cita al documento relevante | 12/26 (46,2 %) | 18/30 (60,0 %) |
| Citas individuales recuperadas | 30/30 (100 %) | 39/41 (95,1 %) |
| Respuestas con citas mal formadas | 0/26 | 0/30 |

El sistema denso mejora la corrección global en 10 puntos porcentuales y recupera el documento de referencia en 20/30 contextos frente a 14/30 de TF-IDF; el fragmento exacto pasa de 13/30 a 16/30. Sin embargo, la fidelidad según el juez disminuye. Los denominadores de las métricas condicionadas a responder son distintos: TF-IDF se abstiene en cuatro preguntas con respuesta. Las citas bien formadas y recuperadas no garantizan que respalden la afirmación.

En inglés, el sistema denso obtiene 24/30 respuestas correctas (80 % global), 22/31 fieles (71,0 %) y 20/31 relevantes (64,5 %); estas dos últimas medidas incluyen una pregunta sin respuesta a la que el modelo respondió. Las 31 respuestas sin abstención limpia contienen citas recuperadas y ninguna mal formada; 20/30 preguntas con respuesta citan el documento relevante. No se evalúa TF-IDF en inglés. En español, las tres respuestas sin evidencia de cada sistema reciben fidelidad negativa del juez (0/3); su relevancia es 2/3 para TF-IDF y 1/3 para el denso.

### R3 a R5. Abstención, idioma y tiempo

| Medida | TF-IDF + LLM (ES) | Denso + LLM (ES) | Denso + LLM (EN) |
|---|---:|---:|---:|
| Abstención limpia correcta (sin respuesta) | 13/16 (81,25 %) | 13/16 (81,25 %) | 1/2 (50 %) |
| Abstención falsa (con respuesta) | 4/30 (13,3 %) | 0/30 | 0/30 |
| Abstención mixta (con respuesta) | 0/30 | 2/30 (6,7 %) | 0/30 |
| Cobertura (con respuesta) | 26/30 (86,7 %) | 30/30 (100 %) | 30/30 (100 %) |
| Idioma esperado | 46/46 (100 %) | 46/46 (100 %) | 29/32 (90,6 %) |
| Mediana de tiempo | 1,31 s | 1,44 s | 1,51 s |
| Percentil 90 de tiempo | 4,32 s | 3,02 s | 4,64 s |

La cobertura se define como ausencia de abstención limpia e incluye las respuestas mixtas. Una abstención mixta combina una respuesta con la frase de abstención, por lo que no se considera una abstención correcta. Las cuatro abstenciones falsas de TF-IDF se producen sin el documento de referencia en el contexto. Ninguno de los sistemas resuelve completamente la abstención sin evidencia. La comparación de latencia en español utiliza las mismas 46 preguntas; los tiempos dependen de la infraestructura y la carga del servidor.

## Comparación entre configuraciones

La v1 utilizaba Qwen2.5 3B e instrucciones que pedían citar fragmentos y responder siempre en español. La v2 utiliza Qwen3 8B, citas a documentos, respuesta en el idioma de la pregunta e instrucciones revisadas de abstención. Conservamos las respuestas de la v1 en `data/respuestas_rag_v1.jsonl`.

| Medida (30 preguntas ES con respuesta) | TF-IDF v1 → v2 | Denso v1 → v2 |
|---|---:|---:|
| Abstención limpia | 13/30 → 4/30 | 9/30 → 0/30 |
| Abstención mixta | 5/30 → 0/30 | 8/30 → 2/30 |
| Cobertura | 17/30 → 26/30 | 21/30 → 30/30 |
| Con cita | 16/17 → 26/26 | 19/21 → 30/30 |
| Todas las citas recuperadas | 16/17 → 26/26 | 18/21 → 29/30 |
| Cita al relevante | 10/17 → 12/26 | 13/21 → 18/30 |
| Citas mal formadas (respuestas) | 1/17 → 0/26 | 3/21 → 0/30 |

La v2 aumenta la cobertura y mejora el formato de las citas. Sin embargo, cambia simultáneamente el generador y el prompt, por lo que no podemos atribuir las diferencias a las instrucciones por separado. La evaluación manual histórica de la v1 se conserva como referencia, pero no se compara directamente con los veredictos de un juez distinto como si fueran la misma medida.

## Validación humana del LLM juez

De las 124 respuestas, 93 no son abstenciones limpias y se evalúan con el juez: 93 juicios de fidelidad, 93 de relevancia y 86 de corrección, 272 en total. Seleccionamos aleatoriamente 30 de estas respuestas con semilla 42. Dos compañeras del equipo las valoraron independientemente, sin consultar los veredictos del juez. Cada una aporta 30 etiquetas de fidelidad, 30 de relevancia y 26 de corrección (cuatro casos no tienen referencia). Las anotaciones se conservan en `data/validacion_juez.csv` y la correspondencia con las respuestas en `data/validacion_juez_claves.json`.

| Criterio | Juez – A: acuerdo / kappa | Juez – B: acuerdo / kappa | A – B: acuerdo / kappa |
|---|---:|---:|---:|
| Fidelidad | 22/30 (73,3 %) / 0,469 | 23/30 (76,7 %) / 0,533 | 29/30 (96,7 %) / 0,933 |
| Relevancia | 23/30 (76,7 %) / 0,173 | 23/30 (76,7 %) / 0,173 | 28/30 (93,3 %) / −0,034 |
| Corrección | 23/26 (88,5 %) / 0,655 | 22/26 (84,6 %) / 0,612 | 23/26 (88,5 %) / 0,698 |

La corrección presenta la mayor concordancia del juez con las evaluadoras; la fidelidad, una concordancia moderada; y la relevancia, una concordancia ajustada por azar reducida. En relevancia ambas compañeras marcan 29 de 30 respuestas como relevantes, pero discrepan sobre cuál no lo es. El desequilibrio explica el kappa ligeramente negativo pese al acuerdo observado del 93,3 %. Los resultados del juez son útiles como aproximación, no como verdad definitiva, especialmente en relevancia.

## Ejemplos y análisis de errores

| Clasificación orientativa (30 preguntas ES con respuesta) | TF-IDF + LLM | Denso + LLM |
|---|---:|---:|
| Sin fallo detectado | 10 | 11 |
| Posible fallo de recuperación | 8 | 1 |
| Fallo de generación | 5 | 8 |
| Posible fallo combinado | 7 | 10 |

El buscador denso reduce los posibles fallos exclusivamente de recuperación, pero no elimina los de generación. La clasificación combina los veredictos del juez, las citas, la abstención y la presencia del documento o fragmento de referencia; no establece causalidad y depende de la fiabilidad del juez.

- **q001 (denso, acierto):** identifica el permiso A1 para una persona de 16 años y cita el artículo recuperado `BOE-A-2009-9481_a4`.
- **q005 (denso, posible recuperación):** para una retención de agosto de 2012 recupera una disposición distinta de la esperada. El juez considera incorrecta la respuesta frente al pasaje de referencia.
- **q010 (denso, posible fallo combinado):** no recupera el artículo 41 del Estatuto de los Trabajadores; responde con el artículo 67 y añade la frase de abstención. La referencia establece siete días desde la notificación.
- **q025 (denso, generación):** recupera el artículo 19 sobre visitas comerciales no solicitadas y da la información esperada, pero cita el artículo 7, no recuperado. El juez acepta la respuesta; la comprobación automática detecta el problema de trazabilidad.
- **e31 (denso, sin respuesta):** aplica reglas de modificación del precio de viajes combinados a una subida del alquiler en lugar de abstenerse. El juez incluso considera fiel la respuesta, pese a la confusión de supuestos.
- **q003 (denso, posible error del juez):** responde hasta cuatro días de permiso por imposibilidad de acceder al trabajo, con el artículo 37 y el fragmento de origen recuperado. El juez rechaza la fidelidad atribuyendo la información a otro artículo.

## Reproducir

Instrucciones completas en el [README](README.md). La ejecución final se realizó con Python 3.11.9, el entorno de `requirements.txt` y el servidor de la UC3M. El notebook verifica los datos del Hito 1 y las huellas SHA-256 de los conjuntos de prueba, construye o reutiliza el índice Chroma en `chroma_hito2/` y guarda las respuestas y los juicios con su configuración. La clave `UC3M_LLM_KEY` se proporciona mediante una variable de entorno, nunca en el código. Como alternativa se puede utilizar Ollama local con `qwen3:8b` y `llama3.1:8b`.

```powershell
.\.venv\Scripts\python.exe -m nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=hito1 --ExecutePreprocessor.timeout=7200 hito_2.ipynb
```

La ejecución final conserva las salidas del notebook, las 124 respuestas, los 272 juicios y las anotaciones. Si no cambia la configuración, las cachés permiten reutilizar las respuestas y los juicios y recalcular las métricas, incluida la concordancia humana. Una nueva generación puede requerir una nueva validación de la muestra.

## Conclusiones, limitaciones y siguiente paso

La recuperación densa supera los dos baselines en Recall@5, Recall@10 y MRR, tanto con las consultas revisadas como con las originales. La mejora se traslada parcialmente a la corrección global del RAG, pero no a todas las dimensiones: persisten respuestas sin respaldo, citas incorrectas y abstenciones insuficientes. El juez tampoco es infalible.

La evaluación tiene un tamaño reducido, un único documento y fragmento de referencia por consulta, y preguntas redactadas o revisadas dentro del equipo. No existe un conjunto de prueba independiente del rediseño del prompt. La comparación entre versiones mezcla cambios de modelo e instrucciones; la validación del juez se limita a 30 respuestas y presenta desequilibrio en algunas etiquetas. Los detectores de idioma y abstención pueden equivocarse. La generación y las latencias dependen del entorno incluso con temperatura 0 y semilla fija. El corpus es limitado y el sistema no sustituye al asesoramiento jurídico profesional.

Como trabajo futuro, planteamos búsqueda híbrida mediante Reciprocal Rank Fusion, re-ranking y mejores mecanismos de abstención y comprobación de citas. De cara al Hito 3, planteamos comparar LoRA/QLoRA con prompting, prestando especial atención a la fidelidad, la corrección y las citas, y sería conveniente reservar consultas independientes para evaluar la generalización.

**Uso de IA.** Usamos ChatGPT para los borradores de las preguntas del Hito 1 y como apoyo en la revisión y mejora del código, la interpretación de resultados y la redacción de la documentación del Hito 2. Usamos Claude (Anthropic) para preparar el código del notebook y de `buscadores_hito1.py`, proponer una primera valoración de las respuestas de la v1 que revisamos y redactar el borrador de la memoria. Las respuestas de la configuración final las genera Qwen3 8B, los juicios automáticos Llama 3.1 8B y las métricas las calcula el [notebook](hito_2.ipynb). Las valoraciones de la muestra de validación humana corresponden a dos compañeras del equipo.
