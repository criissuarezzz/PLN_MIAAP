# Guía de supervivencia del veinteañero

Proyecto de Procesamiento del Lenguaje Natural (UC3M). Queremos que una
pregunta cotidiana sirva para encontrar el artículo o la disposición del BOE
que la responde y generar una respuesta fundamentada en los textos recuperados.

- **Hito 1:** recuperación de información mediante TF-IDF y BM25.
- **Hito 2:** recuperación densa con embeddings multilingües y sistema RAG,
  con evaluación de la recuperación, la generación y el LLM juez.

## Reproducir la ejecución

El Hito 1 se comprobó con Python 3.13.9 y el Hito 2 con Python 3.11.9.
Usa Python 3.11 para preparar un entorno que sirva para los dos notebooks.
Desde la raíz del proyecto, ejecuta en PowerShell:

```powershell
$venvPLN = Join-Path $env:USERPROFILE 'pln-hitos-venv'
py -3.11 -m venv $venvPLN
$pythonPLN = Join-Path $venvPLN 'Scripts/python.exe'
& $pythonPLN -m pip install -r requirements.txt
& $pythonPLN -m unittest test_corpus
& $pythonPLN descargar_corpus.py --comprobar
$env:JUPYTER_PATH = Join-Path $venvPLN 'share/jupyter'
$env:JUPYTER_RUNTIME_DIR = $venvPLN
& $pythonPLN -m ipykernel install --sys-prefix --name hito1
```

En Windows usamos una ruta corta para el entorno porque algunos archivos de
PyTorch superan el límite de longitud si lo creamos dentro de esta carpeta
de OneDrive. Mantén esta terminal abierta para ejecutar el notebook.
En macOS o Linux puedes crear el entorno con `python3.11 -m venv .venv`,
usar `.venv/bin/python` y añadir `$PWD/.venv/share/jupyter` a `JUPYTER_PATH`.

Para repetir el Hito 1 desde PowerShell:

```powershell
& $pythonPLN -m nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=hito1 --ExecutePreprocessor.timeout=300 hito_1.ipynb
```

## De dónde salen los documentos

- `data/raw/boe/` contiene las 11 copias de legislación consolidada. La fecha
  de descarga que figura en el registro original es el **13 de noviembre de 2026**.
  Reconstruimos el corpus el **19 de noviembre de 2026** con esas mismas copias.
- `descargar_corpus.py` toma la última versión disponible de cada precepto en la
  copia local. Extrae párrafos, citas y celdas en orden, una sola vez. Excluye las
  clases editoriales `nota_pie` y `nota_pie_2`, las referencias `refPost` y los
  avisos editoriales identificados dentro de citas. Conserva el texto de las tablas
  en orden de lectura y las citas que forman parte del precepto. La extracción
  aplana el formato de las tablas y se limita al texto del XML.
- `data/corpus.jsonl` contiene **1.395 documentos**. Un documento es un
  precepto de al menos 15 palabras de texto extraído, como un artículo, una
  disposición o un anexo. Solo se incluyen las normas BOE de la lista del script.
  Retiramos los tres archivos de EUR-Lex porque estaban vacíos.
- `data/chunks.jsonl` contiene **2.315 fragmentos** y es el índice de referencia
  para el Hito 2. Los documentos de hasta 300 palabras quedan completos. Los
  largos se cortan en ventanas de 300, con 45 de solapamiento (15 %) y una última
  ventana que puede ser más corta. Cada fragmento guarda ambos IDs y los límites
  de palabra, con inicio inclusivo y fin exclusivo.
- `python descargar_corpus.py` vuelve a escribir los dos JSONL de corpus y
  fragmentos a partir de los XML. Usa `--comprobar` para contrastar el contenido
  guardado con el reconstruido. Una copia ausente, vacía o inválida detiene el
  proceso. Los XML quedan fuera de la ruta de escritura.

## Consultas y evaluación

- En `data/muestra_consultas.jsonl` guardamos los 50 fragmentos que salieron
  al usar la semilla 42 sobre la colección anterior a la limpieza del XML.
  `data/respuestas_llm.jsonl` conserva las preguntas tal como las generó el
  LLM. Para evaluar usamos `data/queries.jsonl`, con las 30 preguntas ya
  revisadas, cada una asociada a su documento y fragmento de origen.
  `data/respaldo_consultas.json` guarda los pasajes que comprueban las
  consultas cuyo fragmento cambió con la limpieza.
  En [REVISION_CONSULTAS.md](REVISION_CONSULTAS.md) explicamos cómo hicimos la revisión.
- [hito_1.ipynb](hito_1.ipynb) aplica el mismo preprocesado a consultas y
  fragmentos. Aprende el vocabulario únicamente de los fragmentos, con
  `min_df=2` y `max_df=0.95`. Conserva negaciones, números y unidades de plazo
  como excepciones al filtrado gramatical y de palabras vacías.
- TF-IDF usa frecuencia sublineal, IDF suavizada y coseno. BM25 usa
  normalización Okapi, IDF positiva de tipo Lucene, `k1=1.5` y `b=0.75`.
  Ambos estiman IDF por fragmento. BM25 calcula su longitud media con los
  tokens que superan el filtrado.
- Para puntuar un documento usamos su mejor fragmento. Si hay un empate,
  usamos el `chunk_id` para ordenar los resultados. Antes de quedarnos con los
  K primeros, quitamos los duplicados y los resultados de puntuación cero.
  Recall@5, Recall@10 y MRR se calculan sobre documentos únicos. MRR usa el ranking
  positivo completo. La tasa de acierto del fragmento se muestra aparte.
- [MILESTONE_1.md](MILESTONE_1.md) resume el trabajo y las métricas. El
  notebook conserva las salidas y el análisis de fallos compartidos.

## Hito 2: sistema RAG

[hito_2.ipynb](hito_2.ipynb) añade recuperación densa y generación sobre los
mismos fragmentos y consultas del Hito 1.

- **Embeddings:** `intfloat/multilingual-e5-base`, con los prefijos `query: ` y
  `passage: ` y vectores normalizados. La longitud máxima es de 512 tokens;
  el fragmento más largo tiene 499 tokens y el porcentaje de truncamiento es 0 %.
- **Base de datos vectorial:** Chroma, con índice HNSW y distancia coseno,
  guardada en `chroma_hito2/`. El notebook la crea si no existe y la reutiliza
  si coinciden el modelo, su revisión, la configuración del índice y las huellas
  del corpus y de los fragmentos. Si alguno de esos datos cambia, la reconstruye
  automáticamente. Para forzar la reconstrucción, retira esa carpeta local.
- **Línea base:** `buscadores_hito1.py` reúne el código de TF-IDF, BM25 y las
  métricas del Hito 1. El notebook comprueba que reproduce sus métricas.
  La comparación utiliza Recall@5, Recall@10 y MRR a nivel de documento.
  En el método denso calculamos esas métricas con el ranking exacto por coseno
  y usamos el índice de Chroma para recuperar los cinco fragmentos del prompt.
- **LLM generador:** Qwen3 8B (`qwen3:8b`), temperatura 0, semilla 42,
  contexto de 8.192 tokens y modo de razonamiento desactivado (`think=False`).
  Recibe los 5 primeros fragmentos con los identificadores de sus documentos.
  Las instrucciones piden responder solo con el contexto, citar las fuentes,
  responder en el idioma de la pregunta y abstenerse si no hay evidencia.
- **LLM juez:** Llama 3.1 8B (`llama3.1:8b`), temperatura 0 y salida JSON.
  Valora fidelidad, relevancia y, si existe un pasaje de referencia, corrección,
  cada criterio en una llamada aparte.
- **Conjuntos de prueba:** `data/queries.jsonl` contiene las 30 preguntas
  revisadas del Hito 1; `data/consultas_sin_respuesta.jsonl`, 16 preguntas sin
  respuesta en la colección; y `data/consultas_ingles.jsonl`, 32 preguntas en
  inglés (30 traducciones y 2 sin respuesta). El notebook comprueba sus huellas
  SHA-256.
- **Evaluación:** comparamos TF-IDF + LLM y Denso + LLM sobre las mismas 46
  preguntas españolas. El sistema denso también se evalúa en inglés.
  Medimos corrección, fidelidad, relevancia, citas, abstención limpia y mixta,
  cobertura, idioma y tiempo de respuesta.
- **Comparación de configuraciones:** conservamos la v1 con Qwen2.5 3B y el
  prompt anterior. La v2 cambia tanto el generador como las instrucciones, por
  lo que la comparación no permite aislar el efecto del prompt.

### Reproducir el Hito 2

Prepara Python 3.11, las dependencias de `requirements.txt` y el kernel `hito1`
como se indica arriba. Ejecuta los comandos del Hito 2 en esa misma terminal.

**Comprobar los resultados publicados.** Desde la raíz, ejecuta en PowerShell:

```powershell
$env:HITO2_MODO = 'guardado'
& $pythonPLN -m nbconvert --to notebook --execute --output hito_2_reproducido.ipynb --ExecutePreprocessor.kernel_name=hito1 --ExecutePreprocessor.timeout=7200 hito_2.ipynb
```

El notebook construye o reutiliza el índice y calcula las métricas de
recuperación. E5 se descarga la primera vez si aún no está disponible en local.
En la prueba desde cero, construir el índice llevó unos 16 minutos en CPU.
Las siguientes ejecuciones reutilizan el índice si coincide la configuración.
Para la generación lee las respuestas, juicios y anotaciones de `data/`.
Este modo no llama a Ollama ni al servidor de la UC3M. Las salidas de la
comprobación quedan en `hito_2_reproducido.ipynb`.

**Repetir la generación.** Hazlo en la misma terminal. Para usar UC3M, define
la clave sin guardarla en el repositorio:

```powershell
$env:UC3M_LLM_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Introduce la API Key" -AsSecureString)).Password
```

Para usar Ollama local, arranca Ollama y ejecuta estos comandos:

```powershell
Remove-Item Env:UC3M_LLM_KEY -ErrorAction SilentlyContinue
ollama pull qwen3:8b
ollama pull llama3.1:8b
```

Elige una de las dos opciones. Luego vuelve a ejecutar el comando de
`nbconvert` anterior con `$env:HITO2_MODO = 'generar'`. Las respuestas, los
juicios y la hoja de anotación quedan en `resultados_hito2/uc3m/` o
`resultados_hito2/ollama/`. Si se interrumpe la ejecución, se puede reanudar
con la misma configuración. Para calcular la concordancia humana de esa
ejecución hay que anotar su propia muestra. Si regeneras con otra versión de
los modelos, guarda la hoja y sus claves en otra carpeta antes de crear una nueva. Los tiempos y las respuestas
pueden variar según el servidor y los modelos disponibles. Las explicaciones
del notebook comentan la evaluación publicada, así que para una ejecución
nueva conviene mirar las tablas que acaba de calcular.

### Archivos de evaluación

| Archivo | Contenido |
|---|---|
| `data/respuestas_rag.jsonl` | 124 respuestas de la configuración final, contexto y configuración. |
| `data/respuestas_rag_v1.jsonl` | Respuestas de la primera configuración. |
| `data/valoracion_manual_v1.csv` | Valoraciones de la primera configuración. |
| `data/juez_llm.jsonl` | 272 juicios de Llama 3.1 sobre 93 respuestas evaluables. |
| `data/validacion_juez.csv` | Valoraciones A y B de una muestra de 30 respuestas. |
| `data/validacion_juez_claves.json` | Correspondencia entre la muestra y las respuestas evaluadas. |

Para reproducir la concordancia y el kappa de Cohen, conserva juntos el CSV
de valoraciones y su JSON de claves, así como las respuestas y los juicios
correspondientes. El notebook calcula los resultados automáticamente.
Si se quiere repetir la anotación, las dos personas deben evaluar las mismas
30 respuestas por separado, sin consultar los veredictos del juez ni las
valoraciones de la otra persona. La corrección se deja vacía si no existe
pasaje de referencia.

[MILESTONE_2.md](MILESTONE_2.md) resume las decisiones, los resultados
principales y algunos ejemplos de errores. El notebook conserva las
salidas y las interpretaciones detalladas: preguntas originales frente a
revisadas, recuperación en inglés, comparación entre configuraciones,
validación completa del juez, clasificación de errores, incertidumbre de las
comparaciones y limitaciones.
