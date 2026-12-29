"""AstroRAG lab 3: real MiniLM embeddings and persistent Chroma HNSW."""
import hashlib
import json
import math
import os
import statistics
import sys
import time
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COLLECTION = "astrorag_chunks"
EF_VALUES = (10, 50, 100)
METHOD = "recursive-word-char-split-token-checked-weighted-normalized-mean-v2"
DEMO = [
    "What produces the radio emission of neutral hydrogen in a dark galaxy?",
    "Can the Moon stay above the horizon for two weeks at a pole?",
    "Why does the boundary of a civil time zone not follow longitude?",
    "How does human artificial lighting affect earthshine?",
]

def read_jsonl(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        raise ValueError(f"Empty JSONL: {path}")
    return rows

def sha_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)

def load_inputs(root=ROOT):
    cfg = json.loads((root / "config/settings.json").read_text())
    chunks_path = root / "data/processed/chunks.jsonl"
    chunks = read_jsonl(chunks_path)
    stats_path = root / "reports/lab-2/statistics.json"
    stats = json.loads(stats_path.read_text())
    if len(chunks) != stats["chunks"]:
        raise ValueError("Chunk count differs from Lab 2 statistics")
    by_id = {}
    for c in chunks:
        if not c.get("text", "").strip() or c["chunk_id"] in by_id:
            raise ValueError("Empty text or duplicate chunk ID")
        by_id[c["chunk_id"]] = c
    evaluation = read_jsonl(root / "tests/eval-set.jsonl")
    if not 15 <= len(evaluation) <= 25:
        raise ValueError("Required 15–25 labelled queries")
    if len({e["query"] for e in evaluation}) != len(evaluation):
        raise ValueError("Duplicate evaluation queries")
    for e in evaluation:
        cid = e["relevant_chunk_id"]
        if cid not in by_id or sha_text(by_id[cid]["text"]) != e["chunk_sha256"]:
            raise ValueError(f"Evaluation label mismatch: {cid}. Use the original Lab 2 corpus.")
    return cfg, chunks, evaluation, hashlib.sha256(chunks_path.read_bytes()).hexdigest()

def split_for_model(text, tokenizer, limit):
    """Split at word boundaries; fall back to character boundaries for oversized words."""
    words = text.split()
    if not words:
        raise ValueError("Empty input")
    def visit(ws):
        part = " ".join(ws)
        n = len(tokenizer.encode(part, add_special_tokens=True, truncation=False, verbose=False))
        if n <= limit:
            return [(part, max(1, n - tokenizer.num_special_tokens_to_add(pair=False)))]
        if len(ws) == 1:
            word = ws[0]
            if len(word) < 2:
                raise ValueError("A single character exceeds the model token limit")
            # Punctuation-heavy LaTeX, URLs or other unbroken strings can
            # exceed the model limit even when they form just one word.
            # Split without discarding characters, then check both halves.
            mid = len(word) // 2
            return visit([word[:mid]]) + visit([word[mid:]])
        mid = len(ws) // 2
        return visit(ws[:mid]) + visit(ws[mid:])
    return visit(words)

class Encoder:
    def __init__(self, model_name, dimension, device="cpu", batch_size=32):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name, device=device)
        self.dimension = dimension
        self.batch_size = batch_size
        self.limit = int(self.model.max_seq_length)
        get_dimension = getattr(self.model, "get_embedding_dimension", None)
        if get_dimension is None:
            get_dimension = self.model.get_sentence_embedding_dimension
        if get_dimension() != dimension:
            raise ValueError("Unexpected embedding dimension")
    def encode(self, texts):
        import numpy as np
        pieces, groups = [], []
        for text in texts:
            parts = split_for_model(text, self.model.tokenizer, self.limit)
            start = len(pieces)
            pieces.extend(p for p, _ in parts)
            groups.append((start, len(pieces), [n for _, n in parts]))
        if not pieces:
            raise ValueError("No texts to encode")
        vectors = np.asarray(self.model.encode(pieces, batch_size=self.batch_size,
                    normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False),
                    dtype=np.float32)
        if vectors.shape != (len(pieces), self.dimension) or not np.isfinite(vectors).all():
            raise ValueError("Invalid embedding output")
        out = []
        for start, end, weights in groups:
            v = np.average(vectors[start:end], axis=0, weights=weights)
            norm = np.linalg.norm(v)
            if not np.isfinite(norm) or norm <= 0:
                raise ValueError("Invalid zero embedding")
            out.append((v / norm).astype(np.float32))
        return np.stack(out), {"segments": len(pieces), "split_texts": sum(b-a > 1 for a,b,_ in groups)}

def chroma_metadata(chunk):
    # Keep searchable scalar metadata and a lossless representation of all Lab 2 fields.
    meta = {k: v for k, v in chunk.items() if k != "text"}
    scalars = {k: v for k, v in meta.items() if isinstance(v, (str, int, float, bool))}
    scalars["metadata_json"] = json.dumps(meta, ensure_ascii=False, sort_keys=True)
    return scalars

def make_collection(path, chunks, vectors, ef):
    import chromadb
    client = chromadb.PersistentClient(path=str(path))
    col = client.create_collection(name=COLLECTION, embedding_function=None,
            configuration={"hnsw": {"space": "cosine", "ef_construction": 100,
                "ef_search": ef, "max_neighbors": 16, "num_threads": 1,
                "batch_size": 100, "sync_threshold": 100}})
    for i in range(0, len(chunks), 128):
        cs = chunks[i:i+128]
        col.add(ids=[c["chunk_id"] for c in cs],
                embeddings=vectors[i:i+len(cs)].tolist(),
                documents=[c["text"] for c in cs],
                metadatas=[chroma_metadata(c) for c in cs])
    if col.count() != len(chunks):
        raise RuntimeError("Index count mismatch")
    return client, col

def retrieve(col, vector, k=5):
    result = col.query(query_embeddings=[vector.tolist()], n_results=min(k, col.count()),
                        include=["documents", "metadatas", "distances"])
    return [{"chunk_id": cid, "similarity": 1.0 - float(dist),
             "distance": float(dist), "text": doc,
             "metadata": json.loads(meta["metadata_json"])}
            for cid, dist, doc, meta in zip(result["ids"][0], result["distances"][0],
                    result["documents"][0], result["metadatas"][0])]

def metrics(labels, ranked):
    if not labels or len(labels) != len(ranked):
        raise ValueError("Evaluation length mismatch")
    ranks = [ids.index(target)+1 if target in ids else None for target, ids in zip(labels, ranked)]
    hits5 = sum(r is not None and r <= 5 for r in ranks)
    hits10 = sum(r is not None and r <= 10 for r in ranks)
    return {"hits_at_5": hits5, "hits_at_10": hits10, "recall_at_5": hits5/len(labels),
            "recall_at_10": hits10/len(labels), "ranks": ranks}

def evaluate(col, evaluation, queries, ef):
    col.query(query_embeddings=[queries[0].tolist()], n_results=10, include=["distances"])
    ranked, scores, times = [], [], []
    for vec in queries:
        t = time.perf_counter()
        r = col.query(query_embeddings=[vec.tolist()], n_results=10, include=["distances"])
        times.append((time.perf_counter()-t)*1000)
        ranked.append(r["ids"][0])
        scores.append([1-float(x) for x in r["distances"][0]])
    m = metrics([e["relevant_chunk_id"] for e in evaluation], ranked)
    m.update(ef_search=ef, median_query_ms=statistics.median(times),
             mean_query_ms=statistics.mean(times),
             details=[{"query_id": e["query_id"], "query": e["query"],
                       "relevant_chunk_id": e["relevant_chunk_id"], "rank": rank,
                       "retrieved_ids": ids, "cosine_similarities": sim}
                      for e, rank, ids, sim in zip(evaluation, m.pop("ranks"), ranked, scores)])
    return m

def choose_best(experiments):
    return max(experiments, key=lambda e: (e["recall_at_5"], e["recall_at_10"], -e["ef_search"]))

def disk_size(path):
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())

def build(device="cpu", batch_size=32, root=ROOT):
    import numpy as np
    cfg, chunks, evaluation, corpus_hash = load_inputs(root)
    model = cfg["embedding"]["model"]
    dim = cfg["embedding"]["dimension"]
    index_root = root / cfg["index"]["path"]
    run_id = datetime.now(timezone.utc).strftime("lab3-%Y%m%dT%H%M%S-%fZ")
    run_root = index_root / run_id
    run_root.mkdir(parents=True, exist_ok=False)
    out = root / "reports/lab-3"
    print(f"Encoding {len(chunks)} chunks using {model} on {device}", flush=True)
    encoder = Encoder(model, dim, device, batch_size)
    t = time.perf_counter()
    all_vectors, total_segments, total_split = [], 0, 0
    for i in range(0, len(chunks), 128):
        v, meta = encoder.encode([c["text"] for c in chunks[i:i+128]])
        all_vectors.append(v)
        total_segments += meta["segments"]
        total_split += meta["split_texts"]
        print(f"Encoded {min(i+128, len(chunks))}/{len(chunks)}; split chunks: {total_split}", flush=True)
    vectors = np.concatenate(all_vectors)
    encoding_seconds = time.perf_counter() - t
    queries, _ = encoder.encode([e["query"] for e in evaluation])
    demos, _ = encoder.encode(DEMO)
    experiments = []
    for ef in EF_VALUES:
        path = run_root / f"ef-{ef}"
        t = time.perf_counter()
        client, col = make_collection(path, chunks, vectors, ef)
        construction = time.perf_counter()-t
        result = evaluate(col, evaluation, queries, ef)
        result.update(index_bytes=disk_size(path), build_seconds=construction,
                      collection_path=str(path.relative_to(index_root)))
        experiments.append(result)
        print(f"ef_search={ef}: Recall@5={result['recall_at_5']:.3f} "
              f"Recall@10={result['recall_at_10']:.3f}", flush=True)
    best = choose_best(experiments)
    import chromadb
    selected_path = index_root / best["collection_path"]
    selected_client = chromadb.PersistentClient(path=str(selected_path))
    col = selected_client.get_collection(COLLECTION, embedding_function=None)
    # Save excerpts rather than duplicating whole documents in the report.
    examples = []
    for q, v in zip(DEMO, demos):
        found = retrieve(col, v)
        examples.append({"query": q, "results": [
            {"chunk_id": r["chunk_id"], "similarity": r["similarity"],
             "title": r["metadata"]["title"], "answer_url": r["metadata"]["answer_url"],
             "excerpt": r["text"][:240]} for r in found]})
    stats = {"generated_utc": datetime.now(timezone.utc).isoformat(),
             "model": model, "device": device, "dimension": dim,
             "max_seq_length": encoder.limit, "encoding_method": METHOD,
             "number_of_chunks": len(chunks), "number_of_vectors": col.count(),
             "split_chunks": total_split, "encoder_segments": total_segments,
             "float32_vector_bytes": vectors.nbytes, "encoding_seconds": encoding_seconds,
             "selected_index_bytes": disk_size(selected_path), "corpus_sha256": corpus_hash,
             "evaluation_count": len(evaluation), "metric": "cosine",
             "hnsw_ef_construction": 100, "hnsw_max_neighbors": 16,
             "selected_ef_search": best["ef_search"],
             "selected_collection_path": best["collection_path"],
             "python": sys.version.split()[0], "versions": {x: version(x) for x in
                     ("sentence-transformers", "chromadb", "torch", "numpy")}}
    save_json(out / "index-statistics.json", stats)
    save_json(out / "recall-results.json", {"selection_rule": "max Recall@5, then Recall@10, then lower ef_search",
                 "experiments": experiments})
    save_json(out / "search-examples.json", examples)
    write_report(out, stats, experiments, examples)
    save_json(index_root / "active.json", stats)
    print(json.dumps(stats, indent=2, ensure_ascii=False))
    print("Lab 3 artifacts saved in reports/lab-3/.")

def write_report(out, stats, experiments, examples):
    lines = ["# AstroRAG — ЛБ 3. Векторні представлення даних", "",
             "Автоматично сформований журнал фактичного запуску. Остаточний звіт оформлюється окремо.", "",
             f"- Модель: {stats['model']}, {stats['dimension']} вимірів.",
             f"- Чанки / вектори: {stats['number_of_chunks']} / {stats['number_of_vectors']}.",
             f"- Ліміт моделі: {stats['max_seq_length']} токенів; розбиті чанки: {stats['split_chunks']}; сегменти: {stats['encoder_segments']}.",
             f"- Час кодування: {stats['encoding_seconds']:.2f} с.",
             f"- Розмір вибраної БД: {stats['selected_index_bytes']} байтів.",
             "- Сховище: Chroma, HNSW, cosine; окремі індекси з однаковими векторами і налаштуваннями побудови.",
             "- Кожен довгий чанк поділяється за словами, а наддовгі слова — за символами, до ліміту токенізатора; вектори усереднюються з вагами за кількістю токенів і нормалізуються.",
             "", "## Підбір ef_search", "",
             "| ef_search | Recall@5 | Recall@10 | Медіана запиту, мс | Розмір БД, байт |",
             "|---:|---:|---:|---:|---:|"]
    for e in experiments:
        lines.append(f"| {e['ef_search']} | {e['recall_at_5']:.3f} | {e['recall_at_10']:.3f} | {e['median_query_ms']:.3f} | {e['index_bytes']} |")
    lines += ["", f"Вибрано ef_search={stats['selected_ef_search']}.", "",
              "Набір із 20 англомовних запитів підготовлено за десятьма документами вибірки ЛБ 2; один еталонний чанк на запит. Інші релевантні чанки можуть бути не позначені. Це набір підбору параметрів, а не незалежний тест.", "",
              "## Приклади пошуку (top-5)"]
    for example in examples:
        lines += ["", f"**{example['query']}**", ""]
        lines += [f"- {r['chunk_id']}: {r['similarity']:.4f} — {r['title']}" for r in example["results"]]
    (out / "report.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
