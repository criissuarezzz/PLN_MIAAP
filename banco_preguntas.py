"""Generación y certificación de preguntas para el Hito 3.

Se usa para dos cosas, con el mismo procedimiento:
- las consultas de desarrollo, que sirven para ajustar sin tocar la prueba;
- el banco de preguntas sugeridas, del que el chatbot elige qué sugerir.

Cada pregunta sale de un fragmento concreto, como las consultas del Hito 1, y su
artículo de origen queda registrado. Una pregunta del banco solo se muestra si
supera la certificación con el RAG del Hito 2 sin cambios (PROTOCOLO_HITO3.md, 5).
"""

import json
import random
import re

import rag_hito2 as R

# Parte de la instrucción del Hito 1 (reformular, no copiar, sin identificadores) y añade lo
# que aprendimos con las consultas de desarrollo: que la pregunta se entienda sin el
# fragmento y que no se generen preguntas de fragmentos sin contenido práctico.
INSTRUCCION_PREGUNTA = (
    "Recibes un fragmento de una ley española. Imagina a una persona joven (entre 16 y 30 años) "
    "que vive en España y tiene una duda práctica que este fragmento resuelve. Escribe la pregunta "
    "que esa persona haría, en español, describiendo su situación con sus propias palabras.\n"
    "- Basa la pregunta solo en el fragmento y asegúrate de que el fragmento la responde.\n"
    "- No copies las palabras ni las expresiones distintivas del texto: reformula.\n"
    "- La pregunta debe entenderse sin haber leído el fragmento: no digas «según el texto», «esta "
    "ley», «esta disposición», «este título» ni nada parecido, ni menciones números de artículo, "
    "nombres de leyes o identificadores.\n"
    "- Si el fragmento no contiene ninguna información práctica para una persona joven (por "
    "ejemplo, solo deroga normas, reparte competencias entre administraciones, define el objeto de "
    "la norma o remite a otros artículos), devuelve una pregunta vacía.\n"
    "Devuelve solo un JSON con el campo \"pregunta\"."
)
INSTRUCCION_TRADUCCION = (
    "You are a professional translator from Spanish to English. The user message contains a "
    "question written in Spanish. Write its translation into natural English, as a young person "
    "living in Spain would ask it. Do not answer the question. Do not add or remove information. "
    "Keep Spanish acronyms (such as IRPF or DNI) as they are. Return only a JSON object with the "
    "field \"english\"."
)
# Expresiones que delatan que la pregunta depende del fragmento y no se entiende sola.
PATRON_AUTORREFERENCIA = re.compile(
    r"\b(este|esta|estos|estas|dicho|dicha|el presente|la presente)\s+(texto|ley|norma|normativa|"
    r"disposición|título|capítulo|artículo|reglamento|real decreto|fragmento|apartado)\b"
    r"|\bsegún el (texto|fragmento)\b|\bthis (law|regulation|title|text|provision)\b",
    re.IGNORECASE)
ESQUEMA_PREGUNTA = {"type": "object", "properties": {"pregunta": {"type": "string"}},
                    "required": ["pregunta"]}
ESQUEMA_TRADUCCION = {"type": "object", "properties": {"english": {"type": "string"}},
                      "required": ["english"]}


def documentos_excluidos(muestra, *conjuntos):
    """Documentos que no pueden entrar en el banco ni en desarrollo: los de las 50
    muestras del Hito 1 (que incluyen los 30 de prueba) y los de otros conjuntos."""
    excluidos = {f["doc_id"] for f in muestra}
    for conjunto in conjuntos:
        excluidos |= {q["doc_origen"] for q in conjunto}
    return excluidos


def muestrear_fragmentos(fragmentos, excluidos, n, semilla):
    """n artículos al azar fuera de los excluidos y, de cada uno, un fragmento al azar."""
    rng = random.Random(semilla)
    por_doc = {}
    for f in fragmentos:
        por_doc.setdefault(f["doc_id"], []).append(f)
    candidatos = sorted(d for d in por_doc if d not in excluidos)
    elegidos = rng.sample(candidatos, n)
    return [rng.choice(por_doc[d]) for d in elegidos]


def generar_pregunta(fragmento):
    """Devuelve la pregunta, o una cadena vacía si el LLM considera que el fragmento
    no tiene contenido práctico."""
    salida = R.llamar_llm(R.MODELO_LLM, INSTRUCCION_PREGUNTA, fragmento["texto"],
                          formato=ESQUEMA_PREGUNTA)
    return json.loads(salida)["pregunta"].strip()


def es_autorreferente(pregunta):
    return bool(PATRON_AUTORREFERENCIA.search(pregunta))


def traducir(pregunta):
    salida = R.llamar_llm(R.MODELO_LLM, INSTRUCCION_TRADUCCION, "Spanish question: " + pregunta,
                          formato=ESQUEMA_TRADUCCION)
    return json.loads(salida)["english"].strip()


def certificar(pregunta, idioma, fragmento_origen, recuperador, fragmentos_por_id,
               documentos_por_id, modelo_juez=R.MODELO_JUEZ):
    """Pasa la pregunta por el RAG del Hito 2 y comprueba los cinco criterios del
    protocolo. Devuelve un registro con la respuesta y el resultado de cada criterio.
    Se detiene en el primer criterio que falla, para no gastar llamadas."""
    doc_origen = fragmento_origen["doc_id"]
    ids = recuperador.buscar(pregunta)
    docs = [fragmentos_por_id[c]["doc_id"] for c in ids]
    registro = {"pregunta": pregunta, "idioma": idioma, "doc_origen": doc_origen,
                "fragmento_origen": fragmento_origen["chunk_id"], "fragmentos_contexto": ids}
    criterios = {"origen_recuperado": doc_origen in docs}
    if criterios["origen_recuperado"]:
        respuesta = R.generar(pregunta, ids, fragmentos_por_id, documentos_por_id)
        registro["respuesta"] = respuesta
        citas, _ = R.analizar_citas(respuesta)
        criterios["sin_abstencion"] = not (R.es_abstencion_limpia(respuesta) or R.es_abstencion_mixta(respuesta))
        criterios["cita_origen"] = doc_origen in citas
        criterios["idioma_correcto"] = R.detectar_idioma(respuesta) == idioma
        if all(criterios.values()):
            juicio = R.juzgar_correccion(pregunta, fragmento_origen["texto"], respuesta, modelo_juez)
            registro["juicio"] = juicio
            criterios["correcta"] = juicio["veredicto"]
    registro["criterios"] = criterios
    registro["certificada"] = len(criterios) == 5 and all(criterios.values())
    return registro
