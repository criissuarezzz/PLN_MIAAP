"""Modelado de tópicos del corpus para el Hito 3.

Reúne el preprocesado, los modelos (LDA y BERTopic), las particiones de
referencia y las métricas internas y externas que fija PROTOCOLO_HITO3.md.
Todas las particiones se evalúan con las mismas funciones y los mismos tokens,
para que sus cifras sean comparables.

La ley y el tema de cada artículo no se usan en ninguna función de este módulo
salvo en `validacion_externa`, que existe precisamente para contrastar con ellos.
"""

import itertools
import math
import random
from collections import Counter, defaultdict

import numpy as np

from buscadores_hito1 import extraer_tokens

# Palabras vacías propias del lenguaje de las leyes, fijadas antes de entrenar
# ningún modelo. Son lemas que aparecen en casi cualquier artículo y no dicen de
# qué trata: estructura de la norma, remisiones y fórmulas jurídicas.
PALABRAS_VACIAS_DOMINIO = {
    "artículo", "apartado", "párrafo", "letra", "número", "capítulo", "título",
    "sección", "disposición", "anexo", "ley", "real", "decreto", "reglamento",
    "norma", "presente", "anterior", "siguiente", "mismo", "dicho", "citado",
    "referido", "previsto", "establecido", "señalado", "dispuesto", "conforme",
    "establecer", "prever", "señalar", "disponer", "referir", "regular",
    "determinar", "considerar", "caso", "efecto", "forma", "término", "supuesto",
    "general", "cualquier", "así", "cuyo", "solo", "sólo", "además", "asimismo",
    "igualmente", "respectivamente", "mediante", "través", "virtud", "acuerdo",
    "texto", "refundido", "aprobar", "aprobado", "vigente", "lugar", "modo",
}
DF_MINIMA = 5          # fragmentos en los que debe aparecer un lema
DF_MAXIMA = 0.5        # proporción máxima de fragmentos
LONGITUD_MINIMA = 3    # caracteres
PALABRAS_PRINCIPALES = 10
PALABRAS_DIVERSIDAD = 25


# ---------------------------------------------------------------- preprocesado

def tokens_para_topicos(fragmentos, nlp):
    """Lemas del Hito 1, sin números, negaciones ni palabras vacías del dominio,
    y filtrados por frecuencia documental. Devuelve una lista por fragmento."""
    crudos = []
    for doc in nlp.pipe((f["texto"] for f in fragmentos), batch_size=32):
        crudos.append([t for t in extraer_tokens(doc)
                       if t.isalpha() and len(t) >= LONGITUD_MINIMA
                       and t not in PALABRAS_VACIAS_DOMINIO])
    df = Counter()
    for tokens in crudos:
        df.update(set(tokens))
    n = len(crudos)
    vocabulario = {t for t, d in df.items() if d >= DF_MINIMA and d / n <= DF_MAXIMA}
    return [[t for t in tokens if t in vocabulario] for tokens in crudos]


# --------------------------------------------------------- palabras principales

def ctfidf(tokens, etiquetas, n=PALABRAS_DIVERSIDAD):
    """Palabras principales de cada grupo de una partición dura con c-TF-IDF
    (la ponderación de BERTopic): frecuencia en el grupo normalizada por su
    tamaño, por log(1 + A / frecuencia total), con A = palabras medias por grupo.
    Los fragmentos con etiqueta -1 (atípicos) no forman grupo."""
    por_grupo = defaultdict(Counter)
    for toks, e in zip(tokens, etiquetas):
        if e != -1:
            por_grupo[e].update(toks)
    total = Counter()
    for c in por_grupo.values():
        total.update(c)
    media = sum(sum(c.values()) for c in por_grupo.values()) / max(len(por_grupo), 1)
    principales = {}
    for g, c in por_grupo.items():
        tam = sum(c.values()) or 1
        puntos = {w: (f / tam) * math.log(1 + media / total[w]) for w, f in c.items()}
        principales[g] = [w for w, _ in sorted(puntos.items(), key=lambda x: (-x[1], x[0]))[:n]]
    return principales


# ------------------------------------------------------------ métricas internas

class Coaparicion:
    """Probabilidades de aparición y coaparición de lemas dentro del fragmento,
    calculadas una vez y compartidas por todos los modelos."""

    def __init__(self, tokens):
        self.n = len(tokens)
        self.conjuntos = [set(t) for t in tokens]
        self.indice = defaultdict(set)
        for i, s in enumerate(self.conjuntos):
            for w in s:
                self.indice[w].add(i)

    def npmi(self, a, b):
        ia, ib = self.indice.get(a, set()), self.indice.get(b, set())
        conjunta = len(ia & ib)
        if not conjunta:
            return -1.0
        p_ab = conjunta / self.n
        p_a, p_b = len(ia) / self.n, len(ib) / self.n
        if p_ab == 1.0:
            return 1.0
        return math.log(p_ab / (p_a * p_b)) / -math.log(p_ab)

    def coherencia(self, palabras):
        pares = list(itertools.combinations(palabras[:PALABRAS_PRINCIPALES], 2))
        return sum(self.npmi(a, b) for a, b in pares) / len(pares) if pares else float("nan")


def diversidad(principales):
    palabras = [w for lista in principales.values() for w in lista[:PALABRAS_DIVERSIDAD]]
    return len(set(palabras)) / len(palabras) if palabras else float("nan")


def estabilidad(listas_por_semilla):
    """Media, entre pares de semillas, de la mejor coincidencia de Jaccard de las
    10 palabras principales de cada tópico con algún tópico de la otra semilla."""
    def jaccard(a, b):
        a, b = set(a[:PALABRAS_PRINCIPALES]), set(b[:PALABRAS_PRINCIPALES])
        return len(a & b) / len(a | b) if a | b else 0.0

    valores = []
    for x, y in itertools.combinations(listas_por_semilla, 2):
        for a in x.values():
            valores.append(max((jaccard(a, b) for b in y.values()), default=0.0))
    return float(np.mean(valores)) if valores else float("nan")


def resumen_interno(coap, principales):
    coherencias = [coap.coherencia(p) for p in principales.values()]
    return {"npmi": float(np.mean(coherencias)), "diversidad": diversidad(principales),
            "topicos": len(principales)}


# -------------------------------------------------------------------- modelos

def entrenar_lda(tokens, k, semilla):
    """LDA de gensim con alpha y eta aprendidos. Devuelve el modelo, la matriz
    fragmento × tópico y las palabras principales de cada tópico."""
    from gensim.corpora import Dictionary
    from gensim.models import LdaModel

    diccionario = Dictionary(tokens)
    bolsa = [diccionario.doc2bow(t) for t in tokens]
    modelo = LdaModel(bolsa, id2word=diccionario, num_topics=k, random_state=semilla,
                      passes=20, iterations=400, alpha="auto", eta="auto",
                      chunksize=len(bolsa), eval_every=None)
    theta = np.zeros((len(bolsa), k))
    for i, b in enumerate(bolsa):
        for t, p in modelo.get_document_topics(b, minimum_probability=0.0):
            theta[i, t] = p
    principales = {t: [w for w, _ in modelo.show_topic(t, PALABRAS_DIVERSIDAD)] for t in range(k)}
    return modelo, theta, principales


def entrenar_bertopic(tokens, embeddings, tamano_minimo, semilla):
    """BERTopic con embeddings e5 precalculados, UMAP y HDBSCAN con semilla fija y
    c-TF-IDF sobre los mismos lemas que el resto de modelos."""
    from bertopic import BERTopic
    from hdbscan import HDBSCAN
    from sklearn.feature_extraction.text import CountVectorizer
    from umap import UMAP

    umap = UMAP(n_neighbors=15, n_components=5, min_dist=0.0, metric="cosine",
                random_state=semilla)
    hdbscan = HDBSCAN(min_cluster_size=tamano_minimo, metric="euclidean",
                      cluster_selection_method="eom", prediction_data=True)
    vectorizador = CountVectorizer(token_pattern=r"\S+", lowercase=False)
    modelo = BERTopic(umap_model=umap, hdbscan_model=hdbscan, vectorizer_model=vectorizador,
                      calculate_probabilities=False, verbose=False)
    etiquetas, _ = modelo.fit_transform([" ".join(t) for t in tokens], embeddings)
    return modelo, np.asarray(etiquetas)


def kmeans(matriz, k, semilla):
    from sklearn.cluster import KMeans
    return KMeans(n_clusters=k, n_init=10, random_state=semilla).fit_predict(matriz)


def aleatoria(n, k, semilla):
    rng = random.Random(semilla)
    return np.array([rng.randrange(k) for _ in range(n)])


def matriz_dura(etiquetas, k=None):
    """Convierte una partición dura en matriz fragmento × tópico (one-hot).
    Los atípicos (-1) quedan como fila de ceros."""
    grupos = sorted({e for e in etiquetas if e != -1}) if k is None else list(range(k))
    columna = {g: j for j, g in enumerate(grupos)}
    m = np.zeros((len(etiquetas), len(grupos)))
    for i, e in enumerate(etiquetas):
        if e != -1:
            m[i, columna[e]] = 1.0
    return m, grupos


# ------------------------------------------------------- de fragmento a artículo

def por_documento(fragmentos, theta):
    """Distribución de tópicos de cada artículo: media de las de sus fragmentos."""
    filas = defaultdict(list)
    for f, fila in zip(fragmentos, theta):
        filas[f["doc_id"]].append(fila)
    return {d: np.mean(v, axis=0) for d, v in filas.items()}


# ----------------------------------------------------------- validación externa

def validacion_externa(documentos_por_id, theta_docs, umbral_mezcla=0.7):
    """Compara el tópico dominante de cada artículo con su ley. Es la única
    función que usa la ley, y solo para evaluar."""
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

    ids = [d for d in theta_docs if theta_docs[d].sum() > 0]
    dominante = [int(np.argmax(theta_docs[d])) for d in ids]
    ley = [documentos_por_id[d]["titulo"] for d in ids]
    por_topico = defaultdict(Counter)
    for t, l in zip(dominante, ley):
        por_topico[t][l] += 1
    pureza = sum(c.most_common(1)[0][1] for c in por_topico.values()) / len(ids)
    cruzan = sum(c.most_common(1)[0][1] / sum(c.values()) < umbral_mezcla
                 for c in por_topico.values())
    topicos_por_ley = defaultdict(set)
    for t, l in zip(dominante, ley):
        topicos_por_ley[l].add(t)
    return {
        "nmi": normalized_mutual_info_score(ley, dominante),
        "ari": adjusted_rand_score(ley, dominante),
        "pureza": pureza,
        "topicos_que_cruzan_leyes": cruzan,
        "topicos_con_articulos": len(por_topico),
        "leyes_en_varios_topicos": sum(len(s) >= 2 for s in topicos_por_ley.values()),
        "articulos_sin_topico": len(theta_docs) - len(ids),
    }
