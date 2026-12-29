"""Generación y certificación de preguntas para el Hito 3.

Se usa para dos cosas, con el mismo procedimiento:
- las consultas de desarrollo, que sirven para ajustar sin tocar la prueba;
- el banco de preguntas sugeridas, del que el chatbot elige qué sugerir.

Cada pregunta sale de un fragmento concreto, como las consultas del Hito 1, y su
artículo de origen queda registrado. Una pregunta del banco solo se muestra si
supera la certificación con el RAG del Hito 2 sin cambios (PROTOCOLO_HITO3.md, 5).
"""

import json
import os
import random
import re
import time

import requests

import rag_hito2 as R

# Modelos que preparan las preguntas. Son de pesos abiertos y están en el servidor de la
# UC3M. No son el generador del RAG (Qwen 3 8B), que no cambia. La primera versión con
# Qwen 3 8B produjo preguntas que la revisión independiente rechazó en su mayoría (7 de 28
# aceptadas): copiaban el título del artículo, adoptaban el punto de vista de la
# Administración o no se entendían sin el fragmento.
MODELO_PREGUNTAS = "qwen3:32b"
MODELO_CRITICO = "gemma2:9b"
# Se puede cambiar con la variable de entorno HITO3_MODELO_TRADUCCION (p. ej. qwen3:8b,
# más rápido) si el servidor va lento; el modelo usado queda en cada registro.
MODELO_TRADUCCION = os.environ.get("HITO3_MODELO_TRADUCCION", MODELO_PREGUNTAS)

# Recoge la instrucción del Hito 1 (reformular, no copiar, sin identificadores) y añade lo
# que aprendimos con las consultas de desarrollo.
INSTRUCCION_PREGUNTA = (
    "Recibes un fragmento de una ley española. Imagina a una persona joven (entre 16 y 30 años) "
    "que vive en España y se encuentra en una situación concreta de su vida que este fragmento "
    "resuelve. Escribe la pregunta que esa persona escribiría en un buscador o un chat, en "
    "español.\n"
    "- La pregunta la hace la persona sobre su propia situación (su trabajo, sus impuestos, su "
    "coche, su beca, una compra...), no una empresa ni una Administración.\n"
    "- El fragmento debe permitir responderla de forma concreta.\n"
    "- Una sola pregunta. No incluyas la respuesta dentro de la pregunta.\n"
    "- Reformula con palabras cotidianas: no copies el título del artículo, ni sus expresiones "
    "distintivas, ni sus términos técnicos si existe una forma corriente de decirlo.\n"
    "- Debe entenderse sin haber leído el fragmento: no menciones «el texto», «la ley», «la "
    "normativa», números de artículo, nombres de leyes ni identificadores.\n"
    "- Si el fragmento no resuelve ninguna duda práctica de una persona joven (por ejemplo, solo "
    "deroga normas, reparte competencias, define el objeto de la norma, fija obligaciones de la "
    "Administración o remite a otra norma o anexo), devuelve una pregunta vacía.\n"
    "Devuelve solo un JSON con el campo \"pregunta\"."
)
INSTRUCCION_CRITICO = (
    "Revisas preguntas creadas para evaluar un buscador de leyes españolas para gente joven. "
    "Recibes un FRAGMENTO de ley y una PREGUNTA. Sé exigente. La pregunta es válida solo si "
    "cumple todo esto:\n"
    "1. El fragmento permite responder de forma concreta lo que se pregunta, no solo el tema.\n"
    "2. No copia expresiones distintivas ni términos técnicos característicos del fragmento o "
    "de su título cuando hay una forma corriente de decirlo.\n"
    "3. Es una sola pregunta, concreta, que haría de verdad una persona joven sobre su propia "
    "situación, se entiende sin leer el fragmento y no menciona artículos, leyes ni la normativa.\n"
    "4. No contiene la respuesta y está escrita en un español correcto.\n"
    "Primero razona brevemente criterio por criterio y después da el veredicto: true si es "
    "válida, false si falla algún criterio."
)
INSTRUCCION_TRADUCCION = (
    "You are a professional translator from Spanish to English. The user message contains a "
    "question written in Spanish. Write its translation into natural, grammatical English, as a "
    "young person living in Spain would ask it. Do not answer the question. Do not add or remove "
    "information. Keep Spanish acronyms (such as IRPF or DNI) as they are. Return only a JSON "
    "object with the field \"english\"."
)
# Expresiones que delatan que la pregunta depende del fragmento y no se entiende sola.
PATRON_AUTORREFERENCIA = re.compile(
    r"\b(este|esta|estos|estas|dicho|dicha|el presente|la presente)\s+(texto|ley|norma|normativa|"
    r"disposición|título|capítulo|artículo|reglamento|real decreto|fragmento|apartado)\b"
    r"|\bsegún (el texto|el fragmento|la normativa|la ley)\b|\bthis (law|regulation|title|text|provision)\b",
    re.IGNORECASE)
ESQUEMA_PREGUNTA = {"type": "object", "properties": {"pregunta": {"type": "string"}},
                    "required": ["pregunta"]}
ESQUEMA_TRADUCCION = {"type": "object", "properties": {"english": {"type": "string"}},
                      "required": ["english"]}
PALABRAS_MINIMAS = 60


def llamar(modelo, instrucciones, mensaje, formato=None, intentos=6):
    """R.llamar_llm con reintentos: el servidor de la UC3M devuelve a veces errores
    504 al cambiar de modelo. Los reintentos no cambian la petición."""
    for intento in range(intentos):
        try:
            return R.llamar_llm(modelo, instrucciones, mensaje, formato=formato)
        except (requests.HTTPError, requests.ConnectionError, requests.Timeout) as error:
            estado = getattr(getattr(error, "response", None), "status_code", None)
            if (estado is not None and estado < 500) or intento == intentos - 1:
                raise
            time.sleep(15 * 2 ** intento)


def documentos_excluidos(muestra, *conjuntos):
    """Documentos que no pueden entrar en el banco ni en desarrollo: los de las 50
    muestras del Hito 1 (que incluyen los 30 de prueba) y los de otros conjuntos."""
    excluidos = {f["doc_id"] for f in muestra}
    for conjunto in conjuntos:
        excluidos |= {q["doc_origen"] for q in conjunto}
    return excluidos


def fragmento_elegible(fragmento, documento):
    """Filtro estructural, que no mira la ley ni el tema: solo artículos (no
    disposiciones derogatorias, transitorias, adicionales o finales), solo el primer
    fragmento del artículo, para que no empiece a mitad de frase, y con texto suficiente."""
    return (documento["seccion"].startswith("Artículo")
            and fragmento["inicio_palabra"] == 0
            and len(fragmento["texto"].split()) >= PALABRAS_MINIMAS)


def muestrear_fragmentos(fragmentos, documentos_por_id, excluidos, n, semilla):
    """n artículos al azar entre los elegibles fuera de los excluidos, con su primer fragmento."""
    rng = random.Random(semilla)
    candidatos = sorted((f for f in fragmentos
                         if f["doc_id"] not in excluidos
                         and fragmento_elegible(f, documentos_por_id[f["doc_id"]])),
                        key=lambda f: f["chunk_id"])
    return rng.sample(candidatos, n)


def generar_pregunta(fragmento):
    """Devuelve la pregunta, o una cadena vacía si el LLM considera que el fragmento
    no tiene contenido práctico."""
    salida = llamar(MODELO_PREGUNTAS, INSTRUCCION_PREGUNTA, fragmento["texto"],
                          formato=ESQUEMA_PREGUNTA)
    return json.loads(salida)["pregunta"].strip()


def es_autorreferente(pregunta):
    return bool(PATRON_AUTORREFERENCIA.search(pregunta))


def criticar(pregunta, fragmento):
    mensaje = f"FRAGMENTO:\n{fragmento['texto']}\n\nPREGUNTA:\n{pregunta}"
    juicio = json.loads(llamar(MODELO_CRITICO, INSTRUCCION_CRITICO, mensaje,
                                     formato=R.ESQUEMA_JUICIO))
    if not isinstance(juicio.get("veredicto"), bool):
        raise ValueError(f"El crítico no devolvió un veredicto válido: {juicio}")
    return juicio


def traducir(pregunta):
    salida = llamar(MODELO_TRADUCCION, INSTRUCCION_TRADUCCION, "Spanish question: " + pregunta,
                          formato=ESQUEMA_TRADUCCION)
    return json.loads(salida)["english"].strip()


def preparar_por_etapas(fragmentos, ruta, aviso=print):
    """Genera, filtra y traduce preguntas para una lista de fragmentos, por etapas
    (todas las generaciones, luego todas las críticas, luego todas las traducciones)
    para que el servidor no cambie de modelo en cada llamada. Guarda el estado en
    `ruta` después de cada llamada y retoma desde ahí si se interrumpe."""
    from descargar_corpus import guardar_jsonl, leer_jsonl

    previos = {r["fragmento_origen"]: r for r in leer_jsonl(ruta)} if ruta.is_file() else {}
    registros = [previos.get(f["chunk_id"]) or {"fragmento_origen": f["chunk_id"],
                                                 "doc_origen": f["doc_id"]} for f in fragmentos]
    por_id = {f["chunk_id"]: f for f in fragmentos}

    def etapa(nombre, pendiente, hacer):
        pendientes = [r for r in registros if pendiente(r)]
        for i, r in enumerate(pendientes, 1):
            hacer(r)
            guardar_jsonl(ruta, registros)
            if i % 10 == 0 or i == len(pendientes):
                aviso(f"{nombre}: {i}/{len(pendientes)}")

    def generar(r):
        r["pregunta"] = generar_pregunta(por_id[r["fragmento_origen"]])
        r["filtro"] = ("vacia" if not r["pregunta"] else
                       "autorreferente" if es_autorreferente(r["pregunta"]) else "pendiente")

    def revisar(r):
        r["critico"] = criticar(r["pregunta"], por_id[r["fragmento_origen"]])
        r["filtro"] = "ok" if r["critico"]["veredicto"] else "rechazada_por_critico"

    def traducir_registro(r):
        r["pregunta_en"] = traducir(r["pregunta"])
        r["modelo_traduccion"] = MODELO_TRADUCCION

    etapa("preguntas", lambda r: "pregunta" not in r, generar)
    etapa("crítico", lambda r: r.get("filtro") == "pendiente", revisar)
    etapa("traducción", lambda r: r.get("filtro") == "ok" and "pregunta_en" not in r, traducir_registro)
    return registros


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
        respuesta = llamar(R.MODELO_LLM, R.INSTRUCCIONES,
                           R.construir_mensaje(pregunta, ids, fragmentos_por_id, documentos_por_id))
        registro["respuesta"] = respuesta
        citas, _ = R.analizar_citas(respuesta)
        criterios["sin_abstencion"] = not (R.es_abstencion_limpia(respuesta) or R.es_abstencion_mixta(respuesta))
        criterios["cita_origen"] = doc_origen in citas
        criterios["idioma_correcto"] = R.detectar_idioma(respuesta) == idioma
        if all(criterios.values()):
            mensaje = (f"PREGUNTA:\n{pregunta}\n\nPASAJE DE REFERENCIA:\n{fragmento_origen['texto']}"
                       f"\n\nRESPUESTA:\n{respuesta}")
            juicio = json.loads(llamar(modelo_juez, R.JUEZ_CORRECCION, mensaje, formato=R.ESQUEMA_JUICIO))
            registro["juicio"] = juicio
            criterios["correcta"] = juicio["veredicto"]
    registro["criterios"] = criterios
    registro["certificada"] = len(criterios) == 5 and all(criterios.values())
    return registro
