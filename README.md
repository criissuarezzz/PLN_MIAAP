# Guía de supervivencia del veinteañero

Proyecto de Procesamiento del Lenguaje Natural (UC3M). Queremos que una
pregunta cotidiana sirva para encontrar el artículo o la disposición del BOE
que la responde y generar una respuesta fundamentada en los textos recuperados.

- **Hito 1:** recuperación de información mediante TF-IDF y BM25.
- **Hito 2:** recuperación densa con embeddings multilingües y sistema RAG,
  con evaluación de la recuperación, la generación y el LLM juez.

## Reproducir la ejecución

El Hito 1 se comprobó con Python 3.13.9 y el Hito 2 se ejecutó con Python
3.11.9. Para reproducir el Hito 2 recomendamos Python 3.11.9. Desde la raíz
del repositorio, en PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest test_corpus
.\.venv\Scripts\python.exe descargar_corpus.py --comprobar
$env:JUPYTER_PATH = Join-Path $PWD '.venv/share/jupyter'
$env:JUPYTER_RUNTIME_DIR = Join-Path $PWD '.venv'
.\.venv\Scripts\python.exe -m ipykernel install --sys-prefix --name hito1
.\.venv\Scripts\python.exe -m nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=hito1 --ExecutePreprocessor.timeout=300 hito_1.ipynb
```

En Windows, si el comando `python` no encuentra tu instalación, usa la ruta de tu
intérprete o `py -3.11 -m venv .venv` para crear el entorno del Hito 2. En macOS y Linux sustituye
`.venv\\Scripts\\python.exe` por `.venv/bin/python` y define
`export JUPYTER_PATH="$PWD/.venv/share/jupyter"`. El primer paso de instalación
descarga el modelo español `es_core_news_sm 3.8.0` para spaCy 3.8.11.
La reconstrucción y la evaluación usan los archivos locales.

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
  guardada en `chroma_hito2/`. El notebook la crea si no existe y después la
  reutiliza. Para reconstruirla, renombra o retira esa carpeta local antes de
  ejecutar el notebook.
- **Línea base:** `buscadores_hito1.py` reúne el código de TF-IDF, BM25 y las
  métricas del Hito 1. El notebook comprueba que reproduce sus métricas.
  La comparación utiliza Recall@5, Recall@10 y MRR a nivel de documento.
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

Desde la raíz del repositorio, prepara el entorno y el kernel como se indica
en el apartado de reproducción anterior. No es necesario volver a ejecutar
el notebook del Hito 1 para lanzar el Hito 2.

**Opción A: servidor de LLMs de la UC3M.** Define la clave en la misma terminal
de PowerShell desde la que ejecutarás el notebook, sin escribirla en el código
ni en un archivo del repositorio:

```powershell
$env:UC3M_LLM_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Introduce la API Key" -AsSecureString)).Password
```

**Opción B: Ollama local.** Si no se utiliza el servidor de la UC3M, instala
[Ollama](https://ollama.com), asegúrate de que está en marcha y descarga
los modelos:

```powershell
Remove-Item Env:UC3M_LLM_KEY -ErrorAction SilentlyContinue
ollama pull qwen3:8b
ollama pull llama3.1:8b
```

Las dos opciones utilizan la API de Ollama. La clave debe mantenerse fuera del
repositorio. Los resultados y tiempos pueden variar entre servidores y versiones
de los modelos.

Con cualquiera de las dos opciones, ejecuta:

```powershell
$env:JUPYTER_PATH = Join-Path $PWD '.venv/share/jupyter'
$env:JUPYTER_RUNTIME_DIR = Join-Path $PWD '.venv'
.\.venv\Scripts\python.exe -m nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=hito1 --ExecutePreprocessor.timeout=7200 hito_2.ipynb
```

La primera ejecución descarga el modelo de embeddings de Hugging Face si no
está disponible localmente, construye o reutiliza el índice vectorial y genera
las respuestas y los juicios que faltan. Los registros se guardan uno a uno
y se reutilizan cuando coincide su configuración. Si se interrumpe la
ejecución, puede continuarse relanzando el notebook.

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

[MILESTONE_2.md](MILESTONE_2.md) resume las decisiones, los resultados y el
análisis de errores. El notebook conserva las salidas y las interpretaciones
detalladas.
