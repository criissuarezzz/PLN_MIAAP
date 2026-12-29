"""Genera las consultas candidatas de desarrollo del Hito 3 (PROTOCOLO_HITO3.md, apartado 2).

Uso (desde la raíz del repo, con UC3M_LLM_KEY definida): python hito3_desarrollo.py
Retoma desde data/hito3/consultas_desarrollo_borrador.jsonl si se interrumpe.
"""

import collections
from pathlib import Path

import banco_preguntas as B
import rag_hito2 as R
from descargar_corpus import guardar_jsonl, leer_jsonl

N_CANDIDATAS = 40
SEMILLA = 2026
RUTA = Path("data/hito3/consultas_desarrollo_borrador.jsonl")

fragmentos = leer_jsonl(Path("data/chunks.jsonl"))
documentos = {d["doc_id"]: d for d in leer_jsonl(Path("data/corpus.jsonl"))}
muestra = leer_jsonl(Path("data/muestra_consultas.jsonl"))
modelos = R.digests(B.MODELO_PREGUNTAS, B.MODELO_CRITICO, R.MODELO_LLM)
print(modelos, flush=True)

seleccion = B.muestrear_fragmentos(fragmentos, documentos, B.documentos_excluidos(muestra),
                                   N_CANDIDATAS, semilla=SEMILLA)
registros = B.preparar_por_etapas(seleccion, RUTA, aviso=lambda m: print(m, flush=True))
for i, r in enumerate(registros, 1):
    r["qid"] = f"d{i:02d}"
    r["modelos"] = modelos
guardar_jsonl(RUTA, registros)

print(collections.Counter(r["filtro"] for r in registros))
for r in registros:
    print(r["qid"], r["filtro"], "|", r["pregunta"], "|", r.get("pregunta_en", ""))
