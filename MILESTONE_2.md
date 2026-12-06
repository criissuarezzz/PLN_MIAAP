# Hito 2 · Guía de supervivencia del veinteañero

En este hito montamos el sistema RAG completo sobre la colección del Hito 1: 1.395 documentos del BOE, 2.315 fragmentos y las mismas 30 consultas revisadas. Cada fragmento se convierte en un embedding con `intfloat/multilingual-e5-base` y se guarda en una base de datos vectorial Chroma. Para responder, recuperamos los 5 fragmentos más parecidos a la pregunta y se los damos a Qwen2.5 3B Instruct, un LLM de pesos abiertos. Cada fragmento lleva el identificador de su documento. Las instrucciones le piden responder solo con esos textos, citar los identificadores de los documentos, responder en el idioma de la pregunta y usar una frase fija cuando no encuentre la respuesta.

**Decisiones.** Elegimos e5 porque es abierto, multilingüe y funciona en CPU. Exige los prefijos `query: ` y `passage: `. Su `max_seq_length` es de 512 tokens. Contamos los tokens de cada fragmento con su propio tokenizador: ningún fragmento se trunca (0 %; máximo de 499 tokens). Chroma usa un índice HNSW con distancia coseno. HNSW es una búsqueda aproximada, así que para las métricas calculamos el ranking completo de forma exacta con los mismos embeddings; coincide con Chroma en los diez primeros fragmentos de las 30 consultas. Usamos k = 5 fragmentos de contexto. El generador usa temperatura 0, semilla 42 y un contexto de 8.192 tokens. Un LLM juez distinto, Llama 3.1 8B, valora la fidelidad, la relevancia y la corrección frente al fragmento de origen. Para comparar con el Hito 1, TF-IDF, BM25 y las métricas están en `buscadores_hito1.py` sin cambios de lógica, y el notebook comprueba que se reproducen las métricas publicadas.

| Método | Preguntas | Recall@5 | Recall@10 | MRR | Doc. 5 frag. |
|---|---|---:|---:|---:|---:|
| TF-IDF + coseno (Hito 1) | revisadas | 0,5667 | 0,6667 | 0,3459 | 0,4667 |
| BM25 (Hito 1) | revisadas | 0,4667 | 0,6667 | 0,3608 | 0,4333 |
| Embeddings e5 + Chroma | revisadas | 0,6667 | 0,8667 | 0,5600 | 0,6667 |
| TF-IDF + coseno (Hito 1) | originales del LLM | 0,5667 | 0,6333 | 0,4174 | 0,5000 |
| BM25 (Hito 1) | originales del LLM | 0,6667 | 0,7333 | 0,4687 | 0,6333 |
| Embeddings e5 + Chroma | originales del LLM | 0,7333 | 0,9333 | 0,5547 | 0,7000 |

La recuperación densa mejora las tres métricas. De los 9 fallos compartidos del Hito 1 deja 7 en el top 10. En q025 (visitas a domicilio) y q030 (alérgenos) pasa a poner el documento correcto en primer lugar, y en q024 («embajada» frente a «misiones diplomáticas») lo sube del puesto 37 al 3. Siguen fuera q009 (puesto 15) y q012 («muere» frente a «fallecimiento», puesto 24). Empeora en q017 (carnet internacional, puesto 32) y q028 (puesto 11), que algún método del Hito 1 acertaba. Como en el Hito 1 revisamos la redacción de las preguntas después de evaluar, repetimos la evaluación con las preguntas originales del LLM. La ventaja del buscador denso se mantiene, así que no se debe a la revisión. La revisión no afecta igual a los tres métodos. A TF-IDF apenas le cambia (mismo Recall@5, Recall@10 algo mejor). BM25 baja en las tres métricas, porque depende de la coincidencia literal. El denso pierde Recall y mantiene el MRR. La columna «Doc. 5 frag.» indica si el documento relevante está entre los 5 fragmentos que recibe el LLM: es lo que de verdad ve el generador. Con las 30 consultas traducidas al inglés con el mismo registro coloquial, el buscador denso obtiene Recall@5 de 0,7333, Recall@10 de 0,8333 y MRR de 0,4899, frente a 0,6667, 0,8667 y 0,5600 en español. Mejora el puesto en 11 consultas y lo empeora en 13, así que la recuperación funciona en inglés de forma parecida, sin ventaja clara en ninguno de los dos idiomas.

**Requisitos funcionales.** Cada requisito tiene su conjunto de prueba y su medida. Comparamos TF-IDF + LLM y Denso + LLM, que solo se diferencian en el buscador:

| Requisito | Conjunto de prueba | Medida |
|---|---|---|
| R1. Responder bien, solo con lo que dicen los documentos y contestando a la pregunta | Respuestas que no son abstención | Corrección frente al fragmento de origen, fidelidad y relevancia según el LLM juez, validado a mano |
| R2. Citar los documentos que respaldan la respuesta | Las mismas respuestas | % de respuestas con cita, con todas las citas a documentos recuperados, que citan el relevante y con citas mal formadas |
| R3. No responder sin evidencia | 16 preguntas sin respuesta y 2 en inglés; las 60 con respuesta | % de abstención correcta; abstención según si el fragmento o el documento estaban en el contexto |
| R4. Responder en el idioma de la pregunta | 32 preguntas en inglés y 46 en español | % en el idioma correcto (`langdetect`) |
| R5. Tiempo de respuesta | Todas las respuestas | Mediana y percentil 90 de búsqueda más generación |

Las preguntas sin respuesta incluyen temas cuyas normas no están en el corpus (alquiler, paro, DNI…) y datos concretos que el corpus no contiene aunque trate el tema (la cuantía del salario mínimo, el precio de una tasa…). Comprobamos cada una leyendo los cinco documentos más cercanos. El juez se valida con 30 respuestas elegidas al azar que dos personas del equipo valoran por separado y a ciegas, sin ver el sistema ni el veredicto del juez. Informamos el acuerdo y el kappa de Cohen con cada persona. El análisis de errores distingue si al LLM le faltó el documento, le faltó el fragmento de origen o lo tenía y falló la generación.

**Cambio de instrucciones.** Una primera versión de las instrucciones del generador (v1), ya evaluada con las mismas 30 consultas, pedía citar el número del fragmento y responder siempre en español. La cambiamos porque el enunciado pide citar los documentos y nuestros requisitos piden responder en el idioma de la pregunta. Como al rediseñarla ya conocíamos sus fallos, conservamos sus respuestas (`data/respuestas_rag_v1.jsonl`) y el notebook compara las dos versiones con las mismas medidas.

> **Pendiente tras ejecutar el notebook:** tabla de resultados por requisito (R1 a R5) con las cifras de los apartados 4.2 a 4.4, la comparación con la v1, el acuerdo entre el juez y las personas, y ejemplos y análisis de errores del apartado 4.5.

**Reproducir.** Instrucciones completas en el [README](README.md). Con el entorno de `requirements.txt`, el notebook comprueba los datos del Hito 1 y la huella de los conjuntos de prueba. Construye el índice de Chroma en `chroma_hito2/` la primera vez y después lo reutiliza. Luego genera las respuestas y los juicios, y calcula todas las métricas. Si existe `UC3M_LLM_KEY` usa el servidor de la UC3M y, si no, un Ollama local con `qwen2.5:3b` y `llama3.1:8b`:

```powershell
.\.venv\Scripts\python.exe -m nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=hito1 --ExecutePreprocessor.timeout=7200 hito_2.ipynb
```

Las respuestas y los juicios se guardan uno a uno con su configuración, y se reutilizan si no cambia; una ejecución interrumpida continúa donde se quedó. Después de rellenar `data/validacion_juez.csv` hay que volver a ejecutar el notebook.

> **Pendiente de revisar tras ejecutar:** el siguiente paso depende de los nuevos resultados.

**Siguiente paso.** La recuperación ya no es el problema principal: el modelo de 3B se abstiene demasiado y sigue mal el formato. En el Hito 3 haremos la extensión de LoRA/QLoRA frente a prompting: ajustaremos el modelo para responder con cita a partir de los fragmentos y lo compararemos con mejorar las instrucciones con ejemplos, usando estas mismas 30 consultas y la misma valoración.

**Uso de IA.** Usamos ChatGPT para los borradores de las preguntas del Hito 1. Usamos Claude (Anthropic) para preparar el código del notebook y de `buscadores_hito1.py`, para proponer una primera valoración de las respuestas, que revisamos, y para redactar esta memoria. Las métricas las calcula el [notebook](hito_2.ipynb) y las respuestas las genera Qwen2.5 3B.
