# Protocolo del Hito 3 · Sugerencia de temas relacionados

Este protocolo fija las decisiones de diseño y de evaluación **antes de ver ningún
resultado**. Si alguna decisión cambia durante el trabajo, se anotará al final, en
*Cambios respecto al protocolo*, con su fecha y su motivo, y la versión original
seguirá en el historial de git.

## 1. Funcionalidad

Después de cada respuesta, el chatbot sugiere **tres temas relacionados pero
distintos** del que acaba de responder. Cada tema se muestra con su etiqueta y una
**pregunta sugerida** que el sistema puede responder. Las sugerencias se calculan
con un modelo de tópicos del corpus.

- Las sugerencias se calculan **después** de generar la respuesta, se guardan en un
  campo aparte y **nunca entran en el prompt** del generador. La respuesta del
  Hito 2 no cambia.
- Tras una abstención, una plantilla fija dice «No tengo información sobre eso.
  Temas que sí cubro: …». No hace afirmaciones nuevas.
- Las sugerencias se muestran en el idioma de la pregunta (español o inglés),
  detectado en cada turno.
- Dentro de una sesión no se repite ninguna pregunta sugerida ya mostrada. No se
  personaliza con el historial del usuario.

## 2. Datos y separación

| Conjunto | Uso |
|---|---|
| 30 consultas con respuesta, 32 en inglés y 16 sin respuesta (Hitos 1 y 2) | **Solo prueba final**, una vez, con todo congelado |
| Unas 20 consultas de desarrollo nuevas, de artículos que no están en la prueba | Ajustes y comprobaciones durante el desarrollo |
| Banco de preguntas sugeridas | Se genera a partir de artículos que no están en la prueba ni en desarrollo |

Se excluyen del banco y del desarrollo los documentos de las 50 muestras del Hito 1
(`muestra_consultas.jsonl`), que incluyen los 30 de la prueba.

**La ley (`titulo`) y el tema (`tema`) de cada artículo no se usan para ninguna
decisión:** ni el preprocesado, ni K, ni las semillas, ni las etiquetas, ni el
mecanismo de sugerencia. Solo se usan para la validación externa del apartado 4 y
para la partición de referencia por ley. El tema es redundante: cada ley tiene un
único tema, así que validamos solo frente a la ley.

## 3. Modelos de tópicos y referencias

- **Unidad:** los 2.315 fragmentos del Hito 2. Las distribuciones por artículo se
  obtienen promediando las de sus fragmentos.
- **LDA** (gensim) sobre los lemas del Hito 1 (`extraer_tokens`), con una lista de
  palabras vacías propias de la ley fijada antes de entrenar.
- **BERTopic** sobre los embeddings e5 del Hito 2 (`passage:`), con UMAP y HDBSCAN
  con semillas fijas. Se informa del porcentaje de fragmentos atípicos (tópico −1).
- **Referencias:** asignación aleatoria con el mismo número de tópicos, k-means
  sobre e5, k-means sobre TF-IDF y la partición por ley.
- **Rejilla de K** para LDA y k-means: 6, 8, 10, 12, 15, 20, 25 y 30. Para BERTopic,
  tamaño mínimo de grupo: 10, 15, 20, 30 y 40. Cada configuración se entrena con
  3 semillas.
- **Métricas internas**, calculadas igual para todos los modelos:
  - coherencia NPMI de las 10 palabras principales, con coaparición dentro del
    fragmento sobre los mismos tokens del Hito 1;
  - diversidad: proporción de palabras distintas entre las 25 principales de todos
    los tópicos;
  - estabilidad: media, entre pares de semillas, de la mejor coincidencia de
    Jaccard entre las 10 palabras principales de cada tópico.

  Las palabras principales de las particiones duras (k-means, ley, aleatoria y
  BERTopic) se obtienen con c-TF-IDF sobre los mismos tokens.
- **Regla de elección de K**, fijada de antemano: entre las configuraciones con
  estabilidad ≥ 0,6 y diversidad ≥ 0,6, la de mayor NPMI. Si ninguna cumple los
  umbrales, la de mayor NPMI y se indica.
- **Modelo para el chatbot:** el de mayor precisión en el test de intrusión de
  palabras (apartado 4). En caso de empate, el de mayor NPMI. El otro modelo se
  queda solo como comparación.

## 4. Validación de los tópicos

- **Frente a la ley:** NMI, ARI y pureza del tópico dominante de cada artículo.
- **Estructura que la ley no da:** número de tópicos cuya ley mayoritaria reúne
  menos del 70 % de sus artículos (tópicos que cruzan leyes) y número de leyes
  repartidas en dos o más tópicos.
- **Test de intrusión de palabras** (Chang et al., 2009): para cada tópico, se
  muestran sus 5 palabras principales y una intrusa (poco probable en ese tópico y
  muy probable en otro). Dos anotadores independientes eligen la intrusa. La
  precisión del modelo es la proporción de aciertos.
- **Etiquetas:** Qwen 3 8B propone una etiqueta en español y otra en inglés a
  partir de las palabras principales y de tres fragmentos representativos, sin el
  título de la ley. Dos anotadores independientes valoran si cada etiqueta es fiel.

## 5. Banco de preguntas sugeridas

- **Generación:** de una muestra aleatoria (semilla 42) de artículos que pueden
  entrar en el banco, Qwen 3 8B escribe una pregunta cotidiana por artículo, como
  en el Hito 1. Después se traduce al inglés.
- **Certificación:** cada pregunta, en cada idioma, se pasa por el RAG del Hito 2,
  sin cambiar nada. Queda certificada si cumple todo esto:
  1. el artículo de origen está entre los 5 documentos recuperados;
  2. la respuesta no es una abstención, ni limpia ni mixta;
  3. la respuesta cita el artículo de origen;
  4. el juez la considera correcta frente al artículo de origen;
  5. la respuesta está en el idioma de la pregunta.
- Solo se muestran preguntas certificadas. Informamos de la **tasa de preguntas que
  superan la certificación** y de una revisión independiente de una muestra. Es una
  garantía empírica para la configuración congelada: si cambian el modelo, el
  prompt o el índice, hay que volver a certificar el banco.

## 6. Mecanismo de sugerencia y referencias

Los tres sistemas eligen preguntas **del mismo banco certificado**, así que solo
difieren en cómo seleccionan:

- **Tópicos:**
  1. la distribución de tópicos de la consulta es la media de las de los 5
     fragmentos recuperados, ponderada por 1/puesto;
  2. el tópico principal es el de mayor peso;
  3. se sugieren los tres tópicos más parecidos a esa distribución, excluido el
     principal;
  4. de cada uno se toma su pregunta certificada más representativa que no trate de
     un documento ya recuperado.
- **Vecinos del buscador** (referencia principal, sin modelo de tópicos): las
  preguntas certificadas de los documentos más cercanos a la consulta según e5,
  excluidos los 5 recuperados, sin repetir documento.
- **Aleatoria** (suelo): tres preguntas certificadas al azar, con semilla fija.

## 7. Evaluación de la funcionalidad

**Métrica principal**, fijada de antemano: el **porcentaje de sugerencias útiles por
consulta** en las 30 consultas con respuesta en español. Una sugerencia es útil si
los dos anotadores la consideran relacionada con la pregunta, útil para quien la
hizo y distinta de lo que ya se ha respondido.

- Los anotadores valoran a ciegas: no saben qué sistema generó cada sugerencia, y el
  orden se mezcla con semilla fija.
- Comparación principal: tópicos frente a vecinos del buscador, con un test de
  signos pareado por consulta e intervalo bootstrap de la diferencia. El acuerdo
  entre anotadores se mide con kappa.

**Métricas secundarias** (descriptivas, con corrección de Holm si se contrastan):

- la misma métrica sobre las 30 consultas en inglés con respuesta;
- novedad: proporción de sugerencias sobre documentos que no estaban entre los
  recuperados;
- cobertura: proporción de tópicos que se sugieren alguna vez;
- repetición en una sesión simulada que encadena las consultas de prueba;
- acierto del idioma de las sugerencias;
- tiempo añadido por consulta, con mediana y percentil 90;
- en las preguntas sin respuesta, proporción de sugerencias que los anotadores
  consideran **engañosas** (insinúan que el tema preguntado está cubierto);
- como comprobación mínima, si el tópico principal coincide con el del documento
  relevante.

**No regresión:**

- en modo guardado, los indicadores del Hito 2 deben salir idénticos;
- las sugerencias no pueden modificar el texto de la respuesta.

Las 16 preguntas sin respuesta se traducen al inglés, porque solo hay 2 en ese
idioma. Con 30 consultas, el estudio no tiene potencia para detectar diferencias
pequeñas, y así se dirá.

## 8. Anotadores

A petición del equipo, los anotadores son **agentes de IA independientes**: un agente
distinto en cada tarea, que no ha participado en el desarrollo ni conoce los
resultados. **No son personas**, y así se declarará en el notebook y en
`MILESTONE_3.md`. Esta validación tiene menos valor que una humana. Por eso se
recomienda que una persona del equipo revise una muestra antes de la entrega final.

## 9. Reproducción

`hito_3.ipynb` tiene dos modos:

- **guardado** (por defecto): no llama al LLM ni vuelve a entrenar. Usa el modelo,
  las asignaciones, las etiquetas, el banco certificado, las anotaciones y las
  sugerencias guardadas en `data/hito3/`.
- **generar**: lo rehace todo en una carpeta aparte.

## Cambios respecto al protocolo

**28-dic-2026 · Generación de preguntas (apartados 2 y 5), antes de usar la prueba.**
La primera versión generaba las preguntas con Qwen 3 8B y la instrucción del Hito 1.
Un revisor independiente aceptó solo 7 de 28 consultas de desarrollo: copiaban el
título del artículo, preguntaban desde el punto de vista de la Administración, no se
entendían sin el fragmento o salían de disposiciones sin contenido práctico. Por eso:

- se usa un generador más potente, también de pesos abiertos: **Qwen 3 32B** del
  servidor de la UC3M. El generador del RAG sigue siendo Qwen 3 8B;
- un **crítico de otra familia (Gemma 2 9B)** revisa cada pregunta con los criterios
  del Hito 1 y descarta las que no los cumplen;
- un filtro automático descarta las preguntas que remiten al texto («esta norma»,
  «según la normativa»…);
- **filtro estructural de fragmentos:** solo el primer fragmento de cada artículo,
  con al menos 60 palabras, sin disposiciones. El filtro no usa la ley ni el tema.

Estos cambios se decidieron solo con las consultas de desarrollo.

**28-dic-2026 · Juez de la certificación (apartado 5).** Se usa Llama 3.1 8B con el
prompt de corrección del Hito 2. Es el único juez de corrección validado frente a
anotaciones humanas (kappa de 0,61 a 0,66 en el Hito 2).

**28-dic-2026 · Comprobación del entorno.** Con el entorno nuevo, el índice de Chroma
reconstruido devuelve exactamente los mismos 5 fragmentos, en el mismo orden, en las
78 consultas guardadas del Hito 2.

**28-dic-2026 · Semilla de los modelos para el chatbot (apartado 3).** El protocolo no
la fijaba. Se usa la primera semilla de la rejilla (42), sin mirar resultados por semilla.

**28-dic-2026 · Generador del crítico.** Gemma 4 no admite salida en JSON en el servidor
de la UC3M (devuelve 404 con `format`). Por eso el crítico es Gemma 2 9B, que también
es de otra familia que el generador.

**28-dic-2026 · Revisión de las etiquetas de los tópicos (apartado 4).** Las etiquetas
se muestran al usuario, pero no son una variable de la evaluación principal. Dos agentes
(C y D) valoraron las 26 etiquetas que propuso Qwen 3 8B: fidelidad, comprensión e
inglés, con kappas de 0,90, 0,78 y 0,76. Las 11 que suspendió al menos uno se volvieron
a generar con Qwen 3 32B, dándole los motivos del rechazo y las demás etiquetas. Un
tercer agente (E) aprobó 10 de las 11. Para el tópico 24 se adoptó su propuesta, acortada
a 6 palabras: «señales de zonas y velocidad recomendada».
