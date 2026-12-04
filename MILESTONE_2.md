# Hito 2 · Guía de supervivencia del veinteañero

> **PENDIENTE antes de entregar:** sustituir cada `[X]` por los valores del notebook ejecutado y revisar las frases marcadas con `[revisar]`. Borrar este aviso.

En este hito montamos el sistema RAG completo sobre la colección del Hito 1: 1.395 documentos del BOE, 2.315 fragmentos y las mismas 30 consultas revisadas. Cada fragmento se convierte en un embedding con `intfloat/multilingual-e5-base` y se guarda en una base de datos vectorial Chroma. Para responder, recuperamos los 5 fragmentos más parecidos a la pregunta y se los damos a Qwen2.5 3B Instruct, un LLM de pesos abiertos servido con Ollama. Las instrucciones le piden responder solo con esos textos, citar el número de cada fragmento y usar una frase fija cuando no encuentre la respuesta.

Para compararlo con el Hito 1, pasamos TF-IDF, BM25 y las métricas a `buscadores_hito1.py` sin cambiar la lógica. El notebook comprueba que se reproducen las métricas publicadas. Medimos la recuperación densa con el mismo protocolo: mejor fragmento por documento, empate por `chunk_id` y MRR sobre el ranking completo. Para la generación comparamos dos sistemas que solo se diferencian en el buscador: TF-IDF + LLM (el mejor buscador del Hito 1 en Recall@5) y Denso + LLM.

| Método | Recall@5 | Recall@10 | MRR |
|---|---:|---:|---:|
| TF-IDF + coseno (Hito 1) | 0,5667 | 0,6667 | 0,3459 |
| BM25 (Hito 1) | 0,4667 | 0,6667 | 0,3608 |
| Embeddings e5 + Chroma | [X] | [X] | [X] |

De los 9 fallos compartidos del Hito 1, el buscador denso deja [X] en el top 10. Empeora frente al Hito 1 en [X] consultas que antes se acertaban. [revisar: comentar uno o dos casos, por ejemplo q024 «embajada» o q012 «muere».]

| Sistema | Doc. en contexto | Cita al relevante | Abstención | Correctas | Parciales | Incorrectas |
|---|---:|---:|---:|---:|---:|---:|
| TF-IDF + LLM | [X] | [X] | [X] | [X] | [X] | [X] |
| Denso + LLM | [X] | [X] | [X] | [X] | [X] | [X] |

Las tres primeras columnas se calculan automáticamente. Las tres últimas son recuentos sobre 30 respuestas valoradas a mano con el fragmento de origen delante (`data/valoracion_manual_hito2.csv`). [revisar: relacionar las respuestas incorrectas con los casos en que el documento no estaba en el contexto.]

**Decisiones y problemas.** Elegimos e5 porque es abierto, multilingüe y funciona en CPU. Exige los prefijos `query: ` y `passage: `. Admite 512 tokens, y [X] fragmentos de 300 palabras superan ese límite y se truncan. HNSW es una búsqueda aproximada y su orden puede variar al recargar el índice. Por eso calculamos el ranking completo para las métricas de forma exacta con los embeddings guardados en Chroma, y comprobamos que coincide con Chroma en los diez primeros fragmentos en [X] de 30 consultas. Ampliamos el contexto de Ollama a 8.192 tokens porque el valor por defecto podía cortar los cinco fragmentos. Guardamos las respuestas con su configuración y sus fragmentos de contexto para no regenerarlas y para que la valoración manual se refiera siempre a las mismas. Las limitaciones siguen siendo una sola etiqueta relevante por consulta y solo 30 consultas, así que cada acierto vale 0,0333. Además, la valoración manual la hace el propio equipo.

**Siguiente paso.** [revisar: elegir la extensión del Hito 3, modelado de temas del corpus o LoRA/QLoRA frente a prompting, y justificarla con los fallos de este hito.]

**Uso de IA.** [revisar: indicar qué herramientas hemos usado y para qué, por ejemplo Claude para preparar el código del notebook y esta memoria.] Las métricas las calcula el [notebook](hito_2.ipynb) y las respuestas las genera Qwen2.5 3B.

