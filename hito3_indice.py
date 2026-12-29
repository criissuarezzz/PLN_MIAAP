"""Reconstruye el índice de Chroma del Hito 2 en otra carpeta y comprueba que la
recuperación reproduce los contextos guardados (PROTOCOLO_HITO3.md, comprobaciones).

No abre chroma_hito2/ del repositorio: crea un índice nuevo, con la misma
configuración y metadatos, en CARPETA. Guarda también los embeddings de los
pasajes (embeddings_e5.npy) para reutilizarlos.

Uso (desde la raíz del repo): python hito3_indice.py CARPETA
"""

import hashlib
import sys
import time
from pathlib import Path

import chromadb
import numpy as np
from sentence_transformers import SentenceTransformer

import rag_hito2 as R
from descargar_corpus import leer_jsonl

CARPETA = Path(sys.argv[1])
CORPUS, CHUNKS = Path("data/corpus.jsonl"), Path("data/chunks.jsonl")


def huella(ruta):
    return hashlib.sha256(ruta.read_text(encoding="utf-8").replace("\r\n", "\n").encode()).hexdigest()


documentos_por_id = {d["doc_id"]: d for d in leer_jsonl(CORPUS)}
fragmentos = leer_jsonl(CHUNKS)
metadatos = {
    "modelo": R.MODELO_EMBEDDINGS,
    "revision": R.REVISION_E5,
    "corpus_sha256": huella(CORPUS),
    "fragmentos_sha256": huella(CHUNKS),
    "configuracion": "coseno; passage: ; normalizado; ef_construction=200; ef_search=200",
}

cliente = chromadb.PersistentClient(path=str(CARPETA / "chroma"))
try:
    coleccion = cliente.get_collection(R.COLECCION)
    valida = coleccion.metadata == metadatos and coleccion.count() == len(fragmentos)
except chromadb.errors.NotFoundError:
    coleccion, valida = None, False

if not valida:
    if coleccion is not None:
        cliente.delete_collection(R.COLECCION)
    coleccion = cliente.create_collection(
        R.COLECCION, metadata=metadatos, embedding_function=None,
        configuration={"hnsw": {"space": "cosine", "ef_construction": 200, "ef_search": 200}})
    modelo = SentenceTransformer(R.MODELO_EMBEDDINGS, revision=R.REVISION_E5)
    inicio = time.perf_counter()
    embeddings = modelo.encode(["passage: " + f["texto"] for f in fragmentos], batch_size=16,
                               normalize_embeddings=True, show_progress_bar=False)
    np.save(CARPETA / "embeddings_e5.npy", embeddings)
    for i in range(0, len(fragmentos), 500):
        lote = fragmentos[i:i + 500]
        coleccion.add(
            ids=[f["chunk_id"] for f in lote],
            embeddings=embeddings[i:i + 500],
            metadatas=[{"doc_id": f["doc_id"],
                        "titulo": documentos_por_id[f["doc_id"]]["titulo"],
                        "seccion": documentos_por_id[f["doc_id"]]["seccion"]} for f in lote])
    print(f"Índice creado en {time.perf_counter() - inicio:.0f} s.", flush=True)

recuperador = R.Recuperador(CARPETA / "chroma")
guardadas = [r for r in leer_jsonl(Path("data/respuestas_rag.jsonl")) if r["sistema"] == "Denso + LLM"]
iguales = sum(recuperador.buscar(r["pregunta"]) == r["fragmentos_contexto"] for r in guardadas)
print(f"Contextos del Hito 2 reproducidos: {iguales}/{len(guardadas)}")
if iguales != len(guardadas):
    raise SystemExit("La recuperación no reproduce el Hito 2.")
