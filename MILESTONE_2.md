# Hito 2 · Guía de supervivencia del veinteañero

En este hito montamos el sistema RAG completo sobre la colección del Hito 1: 1.395 documentos del BOE, 2.315 fragmentos y las mismas 30 consultas revisadas. Cada fragmento se convierte en un embedding con `intfloat/multilingual-e5-base` y se guarda en una base de datos vectorial Chroma. Para responder, recuperamos los 5 fragmentos más parecidos a la pregunta y se los damos a Qwen2.5 3B Instruct, un LLM de pesos abiertos servido con Ollama. Las instrucciones le piden responder solo con esos textos, citar el número de cada fragmento y usar una frase fija cuando no encuentre la respuesta.

Para compararlo con el Hito 1, pasamos TF-IDF, BM25 y las métricas a `buscadores_hito1.py` sin cambiar la lógica. El notebook comprueba que se reproducen las métricas publicadas. Medimos la recuperación densa con el mismo protocolo: mejor fragmento por documento, empate por `chunk_id` y MRR sobre el ranking completo. Para la generación comparamos dos sistemas que solo se diferencian en el buscador: TF-IDF + LLM (el mejor buscador del Hito 1 en Recall@5) y Denso + LLM.

| Método | Recall@5 | Recall@10 | MRR |
|---|---:|---:|---:|
| TF-IDF + coseno (Hito 1) | 0,5667 | 0,6667 | 0,3459 |
| BM25 (Hito 1) | 0,4667 | 0,6667 | 0,3608 |
| Embeddings e5 + Chroma | 0,6667 | 0,8667 | 0,5600 |

La recuperación densa mejora las tres métricas. De los 9 fallos compartidos del Hito 1 deja 7 en el top 10. En q025 (visitas a domicilio) y q030 (alérgenos) pasa a poner el documento correcto en primer lugar, y en q024 («embajada» frente a «misiones diplomáticas») lo sube del puesto 37 al 3. Siguen fuera q009 (puesto 15) y q012 («muere» frente a «fallecimiento», puesto 24). Empeora en q017 (carnet internacional, puesto 32) y q028 (puesto 11), que algún método del Hito 1 acertaba. Frente al mejor puesto de TF-IDF y BM25, mejora en 18 consultas, empeora en 5 e iguala en 7.

| Sistema | Doc. en contexto | Cita al relevante | Abstención | Correctas | Parciales | Incorrectas |
|---|---:|---:|---:|---:|---:|---:|
| TF-IDF + LLM | 0,4667 | 0,3333 | 18 | 5 | 3 | 4 |
| Denso + LLM | 0,6667 | 0,4333 | 16 | 9 | 4 | 1 |

Las dos primeras columnas se calculan automáticamente. Las cuatro últimas son recuentos sobre 30 respuestas por sistema, valoradas a mano con el fragmento de origen delante (`data/valoracion_manual_hito2.csv`). El mejor buscador se traduce en mejores respuestas: Denso + LLM tiene el documento en el contexto en 20 consultas frente a 14 y da casi el doble de respuestas correctas. Las incorrectas de TF-IDF + LLM dan un dato equivocado (q001, edad del permiso), contradicen el texto (q008) o responden con el plazo de otro supuesto (q010). El límite ahora está en el LLM. Se abstiene en más de la mitad de las preguntas, y en al menos 6 casos de Denso + LLM lo hace teniendo el documento en el contexto (20 con el documento y solo 14 respuestas que no son abstención). Tampoco sigue siempre el formato: añade citas a la frase de abstención, usa citas como «[T2]» o devuelve solo «[1] [1]» (q016).

**Decisiones y problemas.** Elegimos e5 porque es abierto, multilingüe y funciona en CPU. Exige los prefijos `query: ` y `passage: `. Admite 512 tokens; ningún fragmento los supera (máximo 499), así que no se trunca ninguno. HNSW es una búsqueda aproximada y su orden puede variar al recargar el índice. Por eso calculamos el ranking completo para las métricas de forma exacta con los embeddings guardados en Chroma. Coincide con Chroma en los diez primeros fragmentos de las 30 consultas. Ampliamos el contexto de Ollama a 8.192 tokens porque el valor por defecto podía cortar los cinco fragmentos. Guardamos las respuestas con su configuración y sus fragmentos de contexto para no regenerarlas y para que la valoración manual se refiera siempre a las mismas. Crear el índice tardó unos 11 minutos en CPU y cada respuesta unos 25 segundos. Las limitaciones siguen siendo una sola etiqueta relevante por consulta y solo 30 consultas, así que cada acierto vale 0,0333. La valoración manual la hace el propio equipo.

**Siguiente paso.** La recuperación ya no es el problema principal: el modelo de 3B se abstiene demasiado y sigue mal el formato. En el Hito 3 haremos la extensión de LoRA/QLoRA frente a prompting: ajustaremos el modelo para responder con cita a partir de los fragmentos y lo compararemos con mejorar las instrucciones con ejemplos, usando estas mismas 30 consultas y la misma valoración.

**Uso de IA.** Usamos ChatGPT para los borradores de las preguntas del Hito 1. Usamos Claude (Anthropic) para preparar el código del notebook y de `buscadores_hito1.py`, para proponer una primera valoración de las respuestas, que revisamos, y para redactar esta memoria. Las métricas las calcula el [notebook](hito_2.ipynb) y las respuestas las genera Qwen2.5 3B.
