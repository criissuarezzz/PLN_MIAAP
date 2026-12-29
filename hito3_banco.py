"""Construye y certifica el banco de preguntas sugeridas (PROTOCOLO_HITO3.md, apartado 5).

Uso (desde la raíz del repo, con UC3M_LLM_KEY definida y el índice creado con
hito3_indice.py en CARPETA):

    python hito3_banco.py CARPETA

Variables de entorno opcionales:
- HITO3_N_BANCO: número de artículos que se muestrean (300 por defecto).
- HITO3_MODELO_TRADUCCION: modelo para traducir al inglés (qwen3:32b por defecto).

Si se interrumpe, al volver a lanzarlo retoma donde lo dejó: guarda el estado
después de cada llamada al servidor en
- data/hito3/banco_borrador.jsonl (pregunta, crítico y traducción por artículo) y
- data/hito3/banco_certificacion.jsonl (resultado del RAG del Hito 2 por pregunta e idioma).
"""

import collections
import json
import os
import sys
from pathlib import Path

import banco_preguntas as B
import rag_hito2 as R
from descargar_corpus import guardar_jsonl, leer_jsonl

CARPETA = Path(sys.argv[1])
N_BANCO = int(os.environ.get("HITO3_N_BANCO", 300))
SEMILLA = 42  # protocolo, apartado 5
BORRADOR = Path("data/hito3/banco_borrador.jsonl")
CERTIFICACION = Path("data/hito3/banco_certificacion.jsonl")

fragmentos = leer_jsonl(Path("data/chunks.jsonl"))
fragmentos_por_id = {f["chunk_id"]: f for f in fragmentos}
documentos = {d["doc_id"]: d for d in leer_jsonl(Path("data/corpus.jsonl"))}
muestra = leer_jsonl(Path("data/muestra_consultas.jsonl"))
desarrollo = leer_jsonl(Path("data/hito3/consultas_desarrollo_borrador.jsonl"))

modelos = R.digests(B.MODELO_PREGUNTAS, B.MODELO_CRITICO, B.MODELO_TRADUCCION,
                    R.MODELO_LLM, R.MODELO_JUEZ)
print("Modelos:", modelos, "| artículos:", N_BANCO, flush=True)

# 1. Preguntas: generación, crítico y traducción, fuera de prueba y desarrollo.
excluidos = B.documentos_excluidos(muestra, desarrollo)
seleccion = B.muestrear_fragmentos(fragmentos, documentos, excluidos, N_BANCO, semilla=SEMILLA)
borrador = B.preparar_por_etapas(seleccion, BORRADOR, aviso=lambda m: print(m, flush=True))
print("Filtro:", dict(collections.Counter(r["filtro"] for r in borrador)), flush=True)

# 2. Certificación con el RAG del Hito 2 congelado, en español y en inglés.
recuperador = R.Recuperador(CARPETA / "chroma")
hechas = leer_jsonl(CERTIFICACION) if CERTIFICACION.is_file() else []
clave = lambda r: (r["fragmento_origen"], r["idioma"])
ya = {clave(r) for r in hechas}
pendientes = [(r, idioma, texto) for r in borrador if r["filtro"] == "ok"
              for idioma, texto in (("es", r["pregunta"]), ("en", r.get("pregunta_en")))
              if texto and (r["fragmento_origen"], idioma) not in ya]
print(f"Certificación: {len(ya)} hechas, {len(pendientes)} pendientes", flush=True)
for i, (r, idioma, texto) in enumerate(pendientes, 1):
    registro = B.certificar(texto, idioma, fragmentos_por_id[r["fragmento_origen"]], recuperador,
                            fragmentos_por_id, documentos)
    registro["modelos"] = modelos
    hechas.append(registro)
    guardar_jsonl(CERTIFICACION, hechas)
    if i % 10 == 0 or i == len(pendientes):
        print(f"certificación: {i}/{len(pendientes)}", flush=True)

# 3. Resumen.
for idioma in ("es", "en"):
    filas = [r for r in hechas if r["idioma"] == idioma]
    if not filas:
        continue
    fallos = collections.Counter(next((c for c, v in r["criterios"].items() if not v), "certificada")
                                 for r in filas)
    print(f"{idioma}: {sum(r['certificada'] for r in filas)}/{len(filas)} certificadas | "
          f"primer criterio que falla: {dict(fallos)}")

modelo_topicos = json.load(open("data/hito3/modelo_bertopic.json"))
topico_de = dict(zip(modelo_topicos["chunk_ids"], modelo_topicos["etiquetas"]))
por_topico = collections.Counter(topico_de[r["fragmento_origen"]] for r in hechas if r["certificada"])
print("Preguntas certificadas por tópico (fragmento de origen):", dict(sorted(por_topico.items())))
