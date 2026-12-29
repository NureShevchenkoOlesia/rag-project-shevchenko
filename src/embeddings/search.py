"""CLI: python -m src.embeddings.search "question" --top-k 5"""
import argparse
import hashlib
import json
from .vector_index import ROOT, COLLECTION, METHOD, Encoder, retrieve

def main():
    parser = argparse.ArgumentParser(description="Search the selected AstroRAG HNSW index")
    parser.add_argument("query")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--device", default="cpu", choices=["cpu", "mps"])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if not args.query.strip() or args.top_k < 1:
        parser.error("nonempty query and positive top-k required")
    cfg = json.loads((ROOT / "config/settings.json").read_text())
    path = ROOT / cfg["index"]["path"]
    if not (path / "active.json").exists():
        parser.error("Build the index first: python -m src.embeddings.build_index")
    active = json.loads((path / "active.json").read_text())
    corpus_hash = hashlib.sha256((ROOT / "data/processed/chunks.jsonl").read_bytes()).hexdigest()
    if active["corpus_sha256"] != corpus_hash or active["encoding_method"] != METHOD:
        parser.error("Index is stale; rebuild it")
    import chromadb
    index_path = path / active["selected_collection_path"]
    if not index_path.is_dir():
        parser.error("Selected index missing; rebuild it")
    col = chromadb.PersistentClient(path=str(index_path)).get_collection(COLLECTION, embedding_function=None)
    if col.count() != active["number_of_vectors"]:
        parser.error("Index count mismatch; rebuild")
    encoder = Encoder(active["model"], active["dimension"], args.device)
    v, _ = encoder.encode([args.query])
    results = retrieve(col, v[0], args.top_k)
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for i, r in enumerate(results, 1):
            print(f"\n{i}. {r['chunk_id']} | cosine={r['similarity']:.4f}")
            print(r["metadata"]["title"])
            print(r["metadata"]["answer_url"])
            print(r["text"][:350])
if __name__ == "__main__":
    main()
