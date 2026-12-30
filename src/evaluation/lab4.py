"""Run six reproducible end-to-end demonstrations on the actual Lab 3 corpus."""
import argparse
import json
import statistics
import time
from datetime import datetime, timezone

from src.embeddings.vector_index import ROOT, save_json
from src.retrieval.hybrid import HybridRetriever, reciprocal_rank_fusion
from src.generation.grounded import OllamaBackend, CONTRACT_VERSION
from src.rag import answer_from_sources

DEMOS = [
    ("D01", "What produces the 21 cm radio emission line of neutral hydrogen?", "exact terminology"),
    ("D02", "Can the Moon stay above the horizon for two weeks at a pole?", "semantic question"),
    ("D03", "Why does the boundary of a civil time zone not follow longitude?", "paraphrase"),
    ("D04", "How does human artificial lighting affect earthshine?", "specialized term"),
    ("D05", "Do gravitational waves of equal amplitude transport different energy if their frequencies differ?", "physics"),
    ("D06", "How do I renew an expired driver's license in Ontario?", "outside astronomy"),
]


def table_escape(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def report_lines(meta, rows):
    lines = ["# AstroRAG — ЛБ 4. Алгоритми пошуку", "",
             "Автоматичний журнал реальних запусків; не є незалежним оцінюванням правильності відповідей.",
             "", f"- Контракт генерації: {meta['generation_contract']}.",
             f"- Модель: `{meta['model']}`, температура {meta['temperature']}; Ollama (локально).",
             f"- Корпус: {meta['chunks']} чанків, SHA-256: `{meta['corpus_sha256']}`.",
             f"- HNSW ef_search: {meta['ef_search']}; top-K=5; глибина кандидатів 20 на метод.",
             "- BM25: k1=1.5, b=0.75, додатна Robertson IDF, Unicode-токенізація без стемінгу.",
             "- RRF: сума 1/(60+rank), ранги починаються з 1; відсутній чанк дає нуль.",
             "- Генерація: до 5 чанків, JSON-контракт claims-v2: твердження та номери джерел, детерміноване оформлення цитат, одна повторна спроба.",
             "- Перевірка цитат встановлює належність джерел, а не достовірність усіх тверджень.",
             "", "## Фактичні підсумки", "",
             f"Завершено прикладів: {len(rows)}/{len(DEMOS)}.",
             f"Валідний контракт: {sum(r['contract_valid'] for r in rows)}/{len(rows)}.",
             "", "| ID | Статус | Контракт | Виклики | Dense, мс | BM25, мс | RRF, мс | Генерація, с |",
             "|---|---|---|---:|---:|---:|---:|---:|"]
    for r in rows:
        lines.append(f"| {r['id']} | {r['status']} | {r['contract_valid']} | {len(r['attempts'])} | "
                     f"{r['dense_ms']:.2f} | {r['bm25_ms']:.2f} | {r['rrf_ms']:.2f} | {r['generation_seconds']:.2f} |")
    lines += ["", "Час dense включає кодування запиту та пошук, BM25 — пошук за готовим індексом, RRF — лише злиття.", ""]
    for r in rows:
        lines += [f"## {r['id']}: {r['query']}", "", f"Категорія: {r['category']}.",
                  "", "| Ранг | Dense (cosine similarity) | BM25 (score) | Hybrid (RRF score) |",
                  "|---:|---|---|---|"]
        for i in range(5):
            cells = []
            for mode, key in (("dense", "similarity"), ("bm25", "bm25_score"), ("hybrid", "rrf_score")):
                hits = r["rankings"][mode]
                cells.append(f"{hits[i]['chunk_id']} ({hits[i][key]:.5f})" if i < len(hits) else "—")
            lines.append(f"| {i+1} | " + " | ".join(cells) + " |")
        lines += ["", "**Фінальна відповідь**", "", r["answer"], "", "**Цитати**", ""]
        if not r["citations"]:
            lines.append("Відсутні.")
        for c in r["citations"]:
            lines.append(f"- [{c['number']}] {c['chunk_id']} — {c['title']} — {c['answer_url']}")
        if r["attempts"]:
            lines += ["", "**Спроби генерації:**"]
            for i, attempt in enumerate(r["attempts"], 1):
                lines.append(f"- {i}: {attempt.get('error', 'валідний вихід')}")
        lines += ["", "**Контекст hybrid (уривки):**", ""]
        for i, hit in enumerate(r["rankings"]["hybrid"], 1):
            lines.append(f"- [{i}] {hit['chunk_id']}: {table_escape(hit['text'][:240])}…")
        lines += [""]
    lines += ["## Межі оцінювання", "",
              "П'ять тематичних запитів і один позатематичний — демонстраційні приклади, не незалежний gold set. "
              "Валідні цитати не гарантують, що твердження справді випливають із джерел. "
              "Коректність відмови D06 і відповідність змісту цитованим фрагментам потребують ручної перевірки. "
              "Корпус обмежений прийнятими відповідями Astronomy Stack Exchange; RRF не оцінює істинність джерел.", ""]
    return "\n".join(lines)


def brief(hits):
    return [{k: v for k, v in h.items()} for h in hits[:5]]


def run(device="cpu", model=None, root=ROOT):
    t = time.perf_counter()
    retriever = HybridRetriever(root, device)
    temperature = retriever.config["generation"]["temperature"]
    model = model or retriever.config["generation"]["model"]
    backend = OllamaBackend(model, temperature)
    # Fail early if server/model is unavailable; do not disguise it as an abstention.
    backend.client.show(model)
    meta = {"generated_utc": datetime.now(timezone.utc).isoformat(), "model": model,
            "generation_contract": CONTRACT_VERSION, "temperature": temperature, "chunks": len(retriever.sparse.chunks),
            "corpus_sha256": retriever.active["corpus_sha256"],
            "ef_search": retriever.active["selected_ef_search"],
            "candidate_k": 20, "top_k": 5, "rrf_k": 60, "device": device,
            "initialization_seconds": time.perf_counter() - t}
    out = root / "reports/lab-4"
    rows = []
    for qid, query, category in DEMOS:
        print(f"{qid}: {query}", flush=True)
        t = time.perf_counter()
        dense = retriever.dense_search(query, 20)
        dense_ms = (time.perf_counter()-t)*1000
        t = time.perf_counter()
        sparse = retriever.sparse_search(query, 20)
        bm25_ms = (time.perf_counter()-t)*1000
        t = time.perf_counter()
        hybrid = reciprocal_rank_fusion(dense, sparse, 5)
        rrf_ms = (time.perf_counter()-t)*1000
        t = time.perf_counter()
        result = answer_from_sources(query, hybrid, backend)
        generation_seconds = time.perf_counter()-t
        rows.append({"id": qid, "query": query, "category": category,
                     "dense_ms": dense_ms, "bm25_ms": bm25_ms, "rrf_ms": rrf_ms,
                     "generation_seconds": generation_seconds,
                     "rankings": {"dense": brief(dense), "bm25": brief(sparse), "hybrid": hybrid}, **result})
        print(f"  dense={dense_ms:.1f} ms; bm25={bm25_ms:.1f} ms; rrf={rrf_ms:.2f} ms; "
              f"status={result['status']}; attempts={len(result['attempts'])}; "
              f"generation={generation_seconds:.1f} s", flush=True)
        print(" ", result["answer"], flush=True)
        save_json(out / "demo-results.json", {"settings": meta, "expected_queries": len(DEMOS),
                                             "completed_queries": len(rows), "results": rows})
        (out / "report.md").write_text(report_lines(meta, rows), encoding="utf-8")
    summary = {"queries": len(rows), "contract_valid": sum(r["contract_valid"] for r in rows),
               "answered": sum(r["status"] == "answered" for r in rows),
               "insufficient_context": sum(r["status"] == "insufficient_context" for r in rows),
               "invalid_output": sum(r["status"] == "invalid_output" for r in rows),
               "generation_error": sum(r["status"] == "generation_error" for r in rows),
               "llm_calls": sum(len(r["attempts"]) for r in rows),
               "median_dense_ms": statistics.median(r["dense_ms"] for r in rows),
               "median_bm25_ms": statistics.median(r["bm25_ms"] for r in rows),
               "median_rrf_ms": statistics.median(r["rrf_ms"] for r in rows),
               "median_generation_seconds": statistics.median(r["generation_seconds"] for r in rows)}
    save_json(out / "summary.json", summary)
    print(json.dumps(summary, indent=2))
    print("Lab 4 artifacts saved in reports/lab-4/. Review actual answers and citations.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", default="cpu", choices=["cpu", "mps"])
    parser.add_argument("--model")
    args = parser.parse_args()
    run(args.device, args.model)


if __name__ == "__main__":
    main()
