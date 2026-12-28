"""Fase 1: rejilla de modelos de tópicos y referencias (solo métricas internas).
Uso (desde la raíz del repo): python hito3_rejilla.py SALIDA_DIR
Tarda unos 25 minutos en CPU. hito_3.ipynb lee sus resultados guardados en data/hito3/."""
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import spacy
from sklearn.feature_extraction.text import TfidfVectorizer

sys.path.insert(0, ".")
import topicos as T
from descargar_corpus import leer_jsonl

SAL = Path(sys.argv[1]); SAL.mkdir(parents=True, exist_ok=True)
CACHE = SAL / "cache"; CACHE.mkdir(exist_ok=True)
SEMILLAS = (42, 43, 44)
KS = (6, 8, 10, 12, 15, 20, 25, 30)
TAMANOS = (10, 15, 20, 30, 40)

documentos = leer_jsonl(Path("data/corpus.jsonl"))
fragmentos = leer_jsonl(Path("data/chunks.jsonl"))
n = len(fragmentos)

ruta_tokens = CACHE / "tokens.pkl"
if ruta_tokens.exists():
    tokens = pickle.loads(ruta_tokens.read_bytes())
else:
    t0 = time.time()
    tokens = T.tokens_para_topicos(fragmentos, spacy.load("es_core_news_sm"))
    ruta_tokens.write_bytes(pickle.dumps(tokens))
    print(f"tokens en {time.time()-t0:.0f} s", flush=True)
print("vocabulario:", len({w for t in tokens for w in t}),
      "| fragmentos sin tokens:", sum(not t for t in tokens), flush=True)

ruta_emb = CACHE / "e5.npy"
if ruta_emb.exists():
    emb = np.load(ruta_emb)
else:
    from sentence_transformers import SentenceTransformer
    t0 = time.time()
    m = SentenceTransformer("intfloat/multilingual-e5-base",
                            revision="d128750597153bb5987e10b1c3493a34e5a4502a")
    emb = m.encode(["passage: " + f["texto"] for f in fragmentos], batch_size=16,
                   normalize_embeddings=True, show_progress_bar=False)
    np.save(ruta_emb, emb)
    print(f"embeddings en {time.time()-t0:.0f} s", flush=True)

coap = T.Coaparicion(tokens)
resultados = []


def registrar(modelo, param, semilla, principales, extra=None):
    r = {"modelo": modelo, "param": param, "semilla": semilla, **T.resumen_interno(coap, principales),
         "principales": {str(k): v for k, v in principales.items()}}
    r.update(extra or {})
    resultados.append(r)
    print(f"{modelo:<14} {param:>3} s{semilla} K={r['topicos']:>3} npmi={r['npmi']:.4f} "
          f"div={r['diversidad']:.3f} {extra or ''}", flush=True)
    (SAL / "rejilla.json").write_text(json.dumps(resultados, ensure_ascii=False))


tfidf = TfidfVectorizer(analyzer=lambda x: x, sublinear_tf=True).fit_transform(tokens)

for k in KS:
    for s in SEMILLAS:
        t0 = time.time()
        _, theta, princ = T.entrenar_lda(tokens, k, s)
        np.save(CACHE / f"theta_lda_{k}_{s}.npy", theta)
        princ_dura = T.ctfidf(tokens, theta.argmax(1))
        registrar("LDA", k, s, princ, {"segundos": round(time.time() - t0, 1),
                                       "npmi_ctfidf_dura": T.resumen_interno(coap, princ_dura)["npmi"]})
        registrar("k-means e5", k, s, T.ctfidf(tokens, (lab := T.kmeans(emb, k, s))))
        np.save(CACHE / f"lab_kme5_{k}_{s}.npy", lab)
        registrar("k-means TF-IDF", k, s, T.ctfidf(tokens, (lab := T.kmeans(tfidf, k, s))))
        np.save(CACHE / f"lab_kmtfidf_{k}_{s}.npy", lab)
        registrar("Aleatoria", k, s, T.ctfidf(tokens, T.aleatoria(n, k, s)))

leyes = {d["doc_id"]: d["titulo"] for d in documentos}
nombres = sorted(set(leyes.values()))
registrar("Ley", len(nombres), 0, T.ctfidf(tokens, [nombres.index(leyes[f["doc_id"]]) for f in fragmentos]))

for tam in TAMANOS:
    for s in SEMILLAS:
        t0 = time.time()
        _, lab = T.entrenar_bertopic(tokens, emb, tam, s)
        np.save(CACHE / f"lab_bertopic_{tam}_{s}.npy", lab)
        registrar("BERTopic", tam, s, T.ctfidf(tokens, lab),
                  {"atipicos": float(np.mean(lab == -1)), "segundos": round(time.time() - t0, 1)})

print("FIN", flush=True)
