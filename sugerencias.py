"""Sugerencia de temas relacionados (Hito 3, PROTOCOLO_HITO3.md, apartados 1 y 6).

Las sugerencias se calculan después de la respuesta, a partir de los fragmentos
que recuperó el RAG del Hito 2, y nunca entran en el prompt del generador. Los
tres sistemas que se comparan eligen preguntas del mismo banco certificado; solo
cambia cómo seleccionan:

- `SugeridorTopicos`: tópicos parecidos al de la consulta, excluido el principal.
- `SugeridorVecinos`: documentos más cercanos a la consulta según e5, sin tópicos.
- `SugeridorAleatorio`: preguntas al azar, como suelo.

Todos aceptan `ya_mostradas` para no repetir preguntas dentro de una sesión.
"""

import random

import numpy as np

import rag_hito2 as R

N_SUGERENCIAS = 3
PLANTILLAS = {
    "es": {"normal": "También te puede interesar:", "abstencion":
           "No tengo información sobre eso. Temas que sí cubro:"},
    "en": {"normal": "You may also be interested in:", "abstencion":
           "I don't have information about that. Topics I do cover:"},
}


def idioma_de(pregunta, respuesta=None):
    """Idioma de las sugerencias: el de la pregunta si es español o inglés; si no,
    el de la respuesta; y, en último término, español."""
    for texto in (pregunta, respuesta):
        if texto:
            idioma = R.detectar_idioma(texto)
            if idioma in PLANTILLAS:
                return idioma
    return "es"


def banco_por_idioma(banco):
    """Solo preguntas certificadas, agrupadas por idioma."""
    por_idioma = {}
    for p in banco:
        if p["certificada"]:
            por_idioma.setdefault(p["idioma"], []).append(p)
    return por_idioma


class SugeridorTopicos:
    """theta: matriz fragmento × tópico; ids: chunk_id de cada fila; similitud:
    matriz tópico × tópico; topico_doc: tópico dominante de cada artículo;
    peso_doc: peso de ese tópico en el artículo (para elegir la más representativa)."""

    nombre = "Tópicos"

    def __init__(self, theta, ids, similitud, topico_doc, peso_doc, banco, fragmentos_por_id):
        self.theta = np.asarray(theta, dtype=float)
        self.fila = {c: i for i, c in enumerate(ids)}
        self.similitud = np.asarray(similitud, dtype=float)
        self.topico_doc = topico_doc
        self.peso_doc = peso_doc
        self.banco = banco_por_idioma(banco)
        self.fragmentos_por_id = fragmentos_por_id

    def distribucion(self, ids_contexto):
        """Media de los tópicos de los fragmentos recuperados, ponderada por 1/puesto."""
        pesos = np.array([1 / p for p in range(1, len(ids_contexto) + 1)])
        filas = self.theta[[self.fila[c] for c in ids_contexto]]
        d = (pesos[:, None] * filas).sum(0)
        return d / d.sum() if d.sum() else d

    def sugerir(self, ids_contexto, idioma, ya_mostradas=()):
        d = self.distribucion(ids_contexto)
        if not d.sum():
            return {"principal": None, "sugerencias": []}
        principal = int(np.argmax(d))
        afinidad = self.similitud.T @ d
        docs_recuperados = {self.fragmentos_por_id[c]["doc_id"] for c in ids_contexto}
        sugerencias = []
        for t in sorted(range(len(afinidad)), key=lambda t: (-afinidad[t], t)):
            if t == principal:
                continue
            candidatas = [p for p in self.banco.get(idioma, [])
                          if self.topico_doc.get(p["doc_origen"]) == t
                          and p["doc_origen"] not in docs_recuperados
                          and p["pregunta"] not in ya_mostradas]
            if candidatas:
                mejor = max(candidatas, key=lambda p: (self.peso_doc[p["doc_origen"]], p["pregunta"]))
                sugerencias.append({**mejor, "topico": t})
            if len(sugerencias) == N_SUGERENCIAS:
                break
        return {"principal": principal, "sugerencias": sugerencias}


class SugeridorVecinos:
    """Referencia sin modelo de tópicos: preguntas de los documentos más cercanos
    a la consulta en el ranking denso, excluidos los recuperados."""

    nombre = "Vecinos del buscador"

    def __init__(self, recuperador, banco, fragmentos_por_id, profundidad=300):
        self.recuperador = recuperador
        self.banco = banco_por_idioma(banco)
        self.fragmentos_por_id = fragmentos_por_id
        self.profundidad = profundidad

    def sugerir(self, pregunta, ids_contexto, idioma, ya_mostradas=()):
        ranking = self.recuperador.buscar(pregunta, k=self.profundidad)
        recuperados = {self.fragmentos_por_id[c]["doc_id"] for c in ids_contexto}
        por_doc = {}
        for p in self.banco.get(idioma, []):
            if p["pregunta"] not in ya_mostradas:
                por_doc.setdefault(p["doc_origen"], p)
        sugerencias, vistos = [], set()
        for c in ranking:
            doc = self.fragmentos_por_id[c]["doc_id"]
            if doc in recuperados or doc in vistos or doc not in por_doc:
                continue
            vistos.add(doc)
            sugerencias.append(por_doc[doc])
            if len(sugerencias) == N_SUGERENCIAS:
                break
        return {"sugerencias": sugerencias}


class SugeridorAleatorio:
    nombre = "Aleatoria"

    def __init__(self, banco, semilla=42):
        self.banco = banco_por_idioma(banco)
        self.semilla = semilla

    def sugerir(self, clave, idioma, ya_mostradas=()):
        rng = random.Random(f"{self.semilla}-{clave}")
        candidatas = [p for p in self.banco.get(idioma, []) if p["pregunta"] not in ya_mostradas]
        return {"sugerencias": rng.sample(candidatas, min(N_SUGERENCIAS, len(candidatas)))}


def texto_sugerencias(sugerencias, idioma, etiquetas, abstencion):
    """Bloque que se muestra debajo de la respuesta, en un campo aparte."""
    plantilla = PLANTILLAS[idioma]["abstencion" if abstencion else "normal"]
    lineas = [plantilla]
    for s in sugerencias:
        etiqueta = etiquetas.get(s.get("topico"), {}).get(idioma) if etiquetas else None
        lineas.append(f"- {etiqueta}: {s['pregunta']}" if etiqueta else f"- {s['pregunta']}")
    return "\n".join(lineas)
