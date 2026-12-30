"""AstroRAG end-to-end CLI; imported by the Lab 4/5 evaluators."""
import argparse
import json
import time
from pathlib import Path

from src.embeddings.vector_index import save_json
from src.retrieval.hybrid import HybridRetriever
from src.generation.grounded import OllamaBackend, generate, ABSTENTION


def answer_question(query, retriever, backend, mode="hybrid", top_k=5, candidate_k=20):
    if not 3 <= top_k <= 5:
        raise ValueError("top_k must be 3–5")
    start = time.perf_counter()
    sources = retriever.search(query, top_k, candidate_k, mode)
    retrieval_ms = (time.perf_counter() - start) * 1000
    result = answer_from_sources(query, sources, backend)
    return {"query": query, "mode": mode, "top_k": top_k, "candidate_k": candidate_k,
            "retrieval_ms": retrieval_ms, "sources": sources, **result}


def answer_from_sources(query, sources, backend):
    if not sources:
        return {"status": "insufficient_context", "answer": ABSTENTION,
                "citations": [], "contract_valid": True, "attempts": []}
    return generate(query, sources, backend)


def main():
    p = argparse.ArgumentParser(description="AstroRAG — local astronomy question answering")
    p.add_argument("query")
    p.add_argument("--mode", choices=["dense", "bm25", "hybrid"], default="hybrid")
    p.add_argument("--top-k", type=int, choices=[3, 4, 5], default=5)
    p.add_argument("--candidate-k", type=int, default=20)
    p.add_argument("--model", default=None)
    p.add_argument("--device", choices=["cpu", "mps"], default="cpu")
    p.add_argument("--output", type=Path)
    p.add_argument("--retrieval-only", action="store_true")
    args = p.parse_args()
    if not args.query.strip() or args.candidate_k < args.top_k:
        p.error("Nonempty query and candidate-k >= top-k required")
    retriever = HybridRetriever(device=args.device)
    model = args.model or retriever.config["generation"]["model"]
    if args.retrieval_only:
        result = {"query": args.query, "mode": args.mode,
                  "sources": retriever.search(args.query, args.top_k, args.candidate_k, args.mode)}
    else:
        backend = OllamaBackend(model, retriever.config["generation"]["temperature"])
        result = answer_question(args.query, retriever, backend, args.mode, args.top_k, args.candidate_k)
        result["model"] = model
    if args.output:
        save_json(args.output, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result.get("status") in {"generation_error", "invalid_output"}:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
