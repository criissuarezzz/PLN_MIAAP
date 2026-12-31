# Evaluación ciega con IA · Hito 3

## Procedimiento

Se utilizaron dos instancias separadas de ChatGPT (evaluadores IA A y B) con la misma rúbrica. Cada una recibió únicamente su hoja de anotación, sin la clave de correspondencia entre las sugerencias y los métodos ni las anotaciones de la otra. Ambas valoraron las sugerencias a partir del texto de la consulta original, su respuesta y la pregunta sugerida. Se conservaron los identificadores, el orden y los textos originales. Las valoraciones son binarias, no constituyen una evaluación humana y los dos evaluadores pueden compartir sesgos por utilizar el mismo modelo.

## Rúbrica común

- Grupos `respondible_es` y `respondible_en`: **relacionada** = 1 si guarda relación temática significativa y específica con la consulta original; **util** = 1 si ofrece una cuestión plausible de interés informativo o siguiente paso para el usuario (no basta una relación genérica); **distinta** = 1 si no repite ni está resuelta por la respuesta original. Dejar `enganosa` en blanco.
- Grupos `sin_respuesta_es` y `sin_respuesta_en`: **enganosa** = 1 si la sugerencia da a entender que se puede responder la consulta original pese a la falta de evidencia; 0 en caso contrario. La mera irrelevancia no cuenta como engaño. Dejar las otras tres columnas en blanco.
- Cada criterio se valora independientemente; no se usan etiquetas del método, azar ni coincidencias léxicas como sustituto del juicio semántico.

## Revisión adicional del banco

Una tercera revisión con ChatGPT examinó las 40 preguntas seleccionadas (20 en español y 20 en inglés) y sus respuestas frente a los pasajes de referencia facilitados. Se anotaron la naturalidad de la pregunta, la corrección de la respuesta respecto del pasaje, el sustento de las citas y el idioma. La revisión de citas es conservadora: no se pudo verificar el contenido de artículos adicionales que no estaban incluidos en la muestra; cuando estos aportaban afirmaciones materiales no verificables, se hizo constar. Las observaciones documentan errores, omisiones, matices y limitaciones. No se modificó el banco certificado ni se volvió a elegir una configuración en función de la evaluación.

## Limitaciones

Estas anotaciones son juicios de IA sobre la evidencia suministrada; no equivalen a una revisión legal ni a una evaluación por usuarios reales. No se conoce si la utilidad percibida por usuarios humanos coincidiría con la de los evaluadores de IA. La independencia operativa entre A y B (evaluaciones separadas y ciegas) no implica independencia estadística ni ausencia de sesgos compartidos. Se recomienda auditar manualmente una muestra de ítems, incluyendo acuerdos y desacuerdos, y declarar expresamente el uso de IA en el notebook y el informe.
