"""Dense retrieval over the Lab 3 index, BM25 and reciprocal rank fusion."""
import hashlib
import json
import math
import re
import unicodedata
from collections import Counter, defaultdict

from src.embeddings.vector_index import ROOT, COLLECTION, METHOD, Encoder, read_jsonl, retrieve


def tokenize(text):
    # Unicode words and digits; punctuation/hyphens separate terms.
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())


class BM25:
    """Okapi BM25 with positive Robertson IDF, k1=1.5, b=0.75.

    Index the same chunk text as dense search (no duplicate title weighting).
    Only chunks that share at least one query term are returned.
    """
    def __init__(self, chunks, k1=1.5, b=0.75):
        if not chunks or k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("Invalid BM25 corpus or parameters")
        self.k1, self.b = k1, b
        self.chunks = {}
        self.lengths = {}
        self.postings = defaultdict(dict)
        for chunk in chunks:
            cid = chunk["chunk_id"]
            if cid in self.chunks:
                raise ValueError(f"Duplicate chunk ID: {cid}")
            self.chunks[cid] = chunk
            counts = Counter(tokenize(chunk["text"]))
            self.lengths[cid] = sum(counts.values())
            for term, count in counts.items():
                self.postings[term][cid] = count
        self.avgdl = sum(self.lengths.values()) / len(chunks)
        if not self.avgdl:
            raise ValueError("Corpus contains no searchable terms")

    def search(self, query, top_k=5):
        if top_k < 1:
            raise ValueError("top_k must be positive")
        scores = defaultdict(float)
        n = len(self.chunks)
        for term in sorted(set(tokenize(query))):
            posting = self.postings.get(term, {})
            df = len(posting)
            if not df:
                continue
            idf = math.log1p((n - df + 0.5) / (df + 0.5))
            for cid, tf in posting.items():
                norm = self.k1 * (1 - self.b + self.b * self.lengths[cid] / self.avgdl)
                scores[cid] += idf * tf * (self.k1 + 1) / (tf + norm)
        ranked = sorted(scores, key=lambda cid: (-scores[cid], cid))[:top_k]
        return [{"chunk_id": cid, "bm25_score": scores[cid],
                 "text": self.chunks[cid]["text"],
                 "metadata": {k: v for k, v in self.chunks[cid].items() if k != "text"}}
                for cid in ranked]


def reciprocal_rank_fusion(dense, sparse, top_k=5, k=60):
    """Merge by 1-based rank; use scores only for display, not fusion."""
    if k <= 0 or top_k < 1:
        raise ValueError("k and top_k must be positive")
    scores = defaultdict(float)
    rows = {}
    for name, ranking in (("dense", dense), ("bm25", sparse)):
        seen = set()
        for rank, row in enumerate(ranking, 1):
            cid = row["chunk_id"]
            if cid in seen:
                raise ValueError(f"Duplicate ID in {name} ranking: {cid}")
            seen.add(cid)
            scores[cid] += 1 / (k + rank)
            dest = rows.setdefault(cid, {**row, "dense_rank": None, "bm25_rank": None,
                                         "similarity": None, "bm25_score": None})
            dest[f"{name}_rank"] = rank
            if name == "dense":
                dest["similarity"] = row["similarity"]
            else:
                dest["bm25_score"] = row["bm25_score"]
    ids = sorted(scores, key=lambda cid: (-scores[cid], cid))[:top_k]
    return [{**rows[cid], "rrf_score": scores[cid]} for cid in ids]


class HybridRetriever:
    def __init__(self, root=ROOT, device="cpu"):
        self.root = root
        self.config = json.loads((root / "config/settings.json").read_text())
        corpus_path = root / "data/processed/chunks.jsonl"
        chunks = read_jsonl(corpus_path)
        self.sparse = BM25(chunks)
        index_root = root / self.config["index"]["path"]
        active_path = index_root / "active.json"
        if not active_path.is_file():
            raise RuntimeError("Lab 3 index missing. Run python -m src.embeddings.build_index")
        self.active = json.loads(active_path.read_text())
        if (self.active["corpus_sha256"] != hashlib.sha256(corpus_path.read_bytes()).hexdigest()
                or self.active["encoding_method"] != METHOD
                or self.active["model"] != self.config["embedding"]["model"]
                or self.active["dimension"] != self.config["embedding"]["dimension"]
                or self.active["metric"] != "cosine"):
            raise RuntimeError("Lab 3 index is stale or incompatible. Rebuild with the Lab 3 hotfix.")
        selected = index_root / self.active["selected_collection_path"]
        if not selected.is_dir():
            raise RuntimeError("Selected Chroma directory missing. Rebuild Lab 3 index.")
        import chromadb
        self.client = chromadb.PersistentClient(path=str(selected))
        self.collection = self.client.get_collection(COLLECTION, embedding_function=None)
        if self.collection.count() != len(chunks) or len(chunks) != self.active["number_of_vectors"]:
            raise RuntimeError("Corpus/index count mismatch")
        self.encoder = Encoder(self.active["model"], self.active["dimension"], device)

    def dense_search(self, query, top_k=5):
        if not query.strip() or top_k < 1:
            raise ValueError("Nonempty query and positive top_k required")
        vectors, _ = self.encoder.encode([query])
        return retrieve(self.collection, vectors[0], top_k)

    def sparse_search(self, query, top_k=5):
        return self.sparse.search(query, top_k)

    def search(self, query, top_k=5, candidate_k=20, mode="hybrid"):
        if not query.strip() or not 1 <= top_k <= candidate_k:
            raise ValueError("Nonempty query and 1 <= top_k <= candidate_k required")
        if mode == "dense":
            return self.dense_search(query, top_k)
        if mode == "bm25":
            return self.sparse_search(query, top_k)
        if mode != "hybrid":
            raise ValueError("Unknown retrieval mode")
        return reciprocal_rank_fusion(self.dense_search(query, candidate_k),
                                       self.sparse_search(query, candidate_k), top_k)
