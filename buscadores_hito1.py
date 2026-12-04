"""Buscadores y métricas del Hito 1, reunidos para reutilizarlos en el Hito 2.

El código reproduce el de hito_1.ipynb sin cambios de lógica: mismo
preprocesado con spaCy, mismo vocabulario aprendido de los fragmentos,
TF-IDF sublineal con coseno y BM25 Okapi con k1=1.5 y b=0.75.
hito_2.ipynb comprueba que se obtienen las mismas métricas del Hito 1.
"""

import math
import statistics
from collections import Counter

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

K1 = 1.5
B = 0.75
MIN_DF = 2
MAX_DF = 0.95

CATEGORIAS = {"NOUN", "PROPN", "ADJ", "VERB", "ADV"}
NEGACIONES = {"no", "ni", "nunca", "jamás", "sin", "tampoco"}
UNIDADES_PLAZO = {"día", "semana", "mes", "año", "hora"}


def extraer_tokens(doc_spacy):
    tokens = []
    for token in doc_spacy:
        if token.is_space or token.is_punct:
            continue
        lema = (token.lemma_ or token.text).lower()
        es_excepcion = (
            token.lower_ in NEGACIONES
            or lema in UNIDADES_PLAZO
            or token.like_num
            or token.pos_ == "NUM"
        )
        if es_excepcion or (token.pos_ in CATEGORIAS and not token.is_stop):
            tokens.append(lema)
    return tokens


def _usar_tokens(tokens):
    return tokens


class BuscadoresClasicos:
    """TF-IDF y BM25 sobre los fragmentos, como en el Hito 1."""

    def __init__(self, fragmentos, nlp):
        self.fragmentos = fragmentos
        self.nlp = nlp

        textos = (f["texto"] for f in fragmentos)
        sin_filtrar = [extraer_tokens(d) for d in nlp.pipe(textos, batch_size=32)]

        df = Counter()
        for tokens in sin_filtrar:
            df.update(set(tokens))
        n = len(fragmentos)
        self.vocabulario = {
            lema for lema, frec in df.items() if frec >= MIN_DF and frec / n <= MAX_DF
        }
        self.tokens_fragmentos = [self.filtrar_por_df(t) for t in sin_filtrar]

        self.tfidf = TfidfVectorizer(analyzer=_usar_tokens, sublinear_tf=True)
        self.matriz_tfidf = self.tfidf.fit_transform(self.tokens_fragmentos)

        self.frecuencias = [Counter(t) for t in self.tokens_fragmentos]
        self.longitudes = [len(t) for t in self.tokens_fragmentos]
        self.longitud_media = statistics.mean(self.longitudes)
        frec_doc = Counter()
        for conteos in self.frecuencias:
            frec_doc.update(conteos.keys())
        self.idf_bm25 = {
            t: math.log1p((n - d + 0.5) / (d + 0.5)) for t, d in frec_doc.items()
        }

    def filtrar_por_df(self, tokens):
        return [t for t in tokens if t in self.vocabulario]

    def preprocesar(self, texto):
        return self.filtrar_por_df(extraer_tokens(self.nlp(texto)))

    def puntuar_tfidf(self, tokens):
        return cosine_similarity(self.tfidf.transform([tokens]), self.matriz_tfidf)[0]

    def puntuar_bm25(self, tokens):
        terminos = list(dict.fromkeys(tokens))
        puntuaciones = []
        for conteos, longitud in zip(self.frecuencias, self.longitudes):
            ajuste = K1 * (1 - B + B * longitud / self.longitud_media)
            p = 0.0
            for t in terminos:
                f = conteos[t]
                if f > 0:
                    p += self.idf_bm25[t] * f * (K1 + 1) / (f + ajuste)
            puntuaciones.append(p)
        return puntuaciones

    def ranking(self, pregunta, metodo):
        """Ranking de fragmentos con puntuación positiva para una pregunta en texto."""
        tokens = self.preprocesar(pregunta)
        puntuar = self.puntuar_tfidf if metodo == "TF-IDF" else self.puntuar_bm25
        return ordenar_fragmentos(self.fragmentos, puntuar(tokens))


def ordenar_fragmentos(fragmentos, puntuaciones):
    candidatos = [(f, float(p)) for f, p in zip(fragmentos, puntuaciones) if p > 0]
    return sorted(candidatos, key=lambda par: (-par[1], par[0]["chunk_id"]))


def agrupar_por_documento(ranking_fragmentos):
    vistos = set()
    ranking_documentos = []
    for fragmento, puntuacion in ranking_fragmentos:
        if fragmento["doc_id"] not in vistos:
            vistos.add(fragmento["doc_id"])
            ranking_documentos.append((fragmento["doc_id"], puntuacion))
    return ranking_documentos


def recall_at_k(ranking, relevantes, k):
    return len(relevantes.intersection(ranking[:k])) / len(relevantes)


def primer_puesto_relevante(ranking, relevantes):
    for puesto, doc_id in enumerate(ranking, start=1):
        if doc_id in relevantes:
            return puesto
    return None


def rango_reciproco(puesto):
    return 1 / puesto if puesto is not None else 0.0


def evaluar_ranking(consulta, ranking_fragmentos):
    """Métricas del Hito 1 para una consulta, a partir de su ranking de fragmentos."""
    ids_docs = [d for d, _ in agrupar_por_documento(ranking_fragmentos)]
    ids_chunks = [f["chunk_id"] for f, _ in ranking_fragmentos]
    relevantes = set(consulta["relevant_ids"])
    puesto = primer_puesto_relevante(ids_docs, relevantes)
    fila = {"qid": consulta["qid"], "puesto": puesto, "RR": rango_reciproco(puesto)}
    for k in (5, 10):
        fila[f"Recall@{k}"] = recall_at_k(ids_docs, relevantes, k)
        fila[f"Fragmento@{k}"] = float(consulta["source_chunk"] in ids_chunks[:k])
    return fila