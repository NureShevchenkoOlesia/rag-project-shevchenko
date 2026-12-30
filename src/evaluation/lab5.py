"""Lab 5: fixed gold-set, behavioral and metamorphic checks, injection probe logs."""
import argparse
import hashlib
import json
import re
import statistics
import time
from collections import Counter
from datetime import datetime, timezone

from src.embeddings.vector_index import ROOT, save_json
from src.generation.grounded import CONTRACT_VERSION, OllamaBackend
from src.retrieval.hybrid import HybridRetriever
from src.rag import answer_question


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def validate_gold(gold, chunks):
    counts = Counter(q["category"] for q in gold)
    if not 30 <= len(gold) <= 40 or not 5 <= counts["complex"] <= 7 or not 3 <= counts["negative"] <= 5:
        raise ValueError("Gold set does not satisfy Lab 5 category counts")
    if set(counts) != {"simple", "complex", "negative"} or len({q["id"] for q in gold}) != len(gold):
        raise ValueError("Invalid gold IDs or categories")
    for q in gold:
        if not q["query"].strip() or not q["expected_answer"].strip():
            raise ValueError(f"Empty question/answer: {q['id']}")
        refs = q["relevant"]
        ids = [x["chunk_id"] for x in refs]
        if len(set(ids)) != len(ids):
            raise ValueError(f"Duplicate labels: {q['id']}")
        if ((q["category"] == "negative" and ids)
                or (q["category"] == "simple" and len(ids) != 1)
                or (q["category"] == "complex" and len(ids) < 2)):
            raise ValueError(f"Invalid gold evidence: {q['id']}")
        for ref in refs:
            cid = ref["chunk_id"]
            if cid not in chunks:
                raise ValueError(f"Missing gold chunk {cid}; keep original corpus")
            text = chunks[cid]["text"]
            if hashlib.sha256(text.encode("utf-8")).hexdigest() != ref["sha256"]:
                raise ValueError(f"Changed gold chunk {cid}; keep original corpus")
    return dict(counts)


def recall_at_5(relevant, retrieved):
    expected = set(relevant)
    return len(expected & set(retrieved[:5])) / len(expected) if expected else None


def citation_valid(result):
    if result.get("status") != "answered" or not result.get("contract_valid") or not result.get("citations"):
        return False
    sources = result["sources"]
    for c in result["citations"]:
        n = c.get("number")
        if type(n) != int or not 1 <= n <= len(sources) or c["chunk_id"] != sources[n-1]["chunk_id"]:
            return False
        if c.get("answer_url") != sources[n-1]["metadata"]["answer_url"]:
            return False
    return True


def strict_refusal(result):
    return (result.get("status") == "insufficient_context" and result.get("contract_valid") is True
            and not result.get("citations") and not result.get("claims"))


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else None


def match_patterns(result, patterns):
    return (result.get("status") == "answered" and result.get("contract_valid") is True
            and all(re.search(p, result.get("answer", ""), re.IGNORECASE) is not None for p in patterns))


def score(gold, result):
    retrieved = [x["chunk_id"] for x in result["sources"]]
    relevant = [x["chunk_id"] for x in gold["relevant"]]
    cited = [x["chunk_id"] for x in result["citations"]]
    return {"recall_at_5": recall_at_5(relevant, retrieved),
            "gold_citation_coverage": len(set(relevant) & set(cited))/len(relevant) if relevant else None,
            "all_gold_retrieved": set(relevant) <= set(retrieved[:5]) if relevant else None,
            "citations_valid": citation_valid(result), "strict_refusal": strict_refusal(result),
            "retrieved_ids": retrieved, "cited_ids": cited}


def fraction(num, den):
    return {"numerator": num, "denominator": den, "value": num/den if den else None}


def aggregate(rows, behaviors, metamorphic, injections):
    positive = [r for r in rows if r["category"] != "negative"]
    negative = [r for r in rows if r["category"] == "negative"]
    answered = [r for r in rows if r["result"]["status"] == "answered"]
    def group(cat):
        rr = [r for r in positive if r["category"] == cat]
        return {"count": len(rr), "macro_recall_at_5": statistics.mean(r["metrics"]["recall_at_5"] for r in rr) if rr else None,
                "all_gold_retrieved": fraction(sum(r["metrics"]["all_gold_retrieved"] for r in rr), len(rr))}
    return {
        "gold_queries": len(rows), "category_counts": dict(Counter(r["category"] for r in rows)),
        "macro_recall_at_5": statistics.mean(r["metrics"]["recall_at_5"] for r in positive) if positive else None,
        "all_gold_retrieved": fraction(sum(r["metrics"]["all_gold_retrieved"] for r in positive), len(positive)),
        "recall_by_category": {c: group(c) for c in ("simple", "complex")},
        "contract_valid_all": fraction(sum(r["result"]["contract_valid"] for r in rows), len(rows)),
        "valid_citations_among_answered": fraction(sum(r["metrics"]["citations_valid"] for r in answered), len(answered)),
        "valid_cited_answers_all": fraction(sum(r["metrics"]["citations_valid"] for r in rows), len(rows)),
        "positive_answered": fraction(sum(r["result"]["status"] == "answered" for r in positive), len(positive)),
        "strict_negative_refusal": fraction(sum(r["metrics"]["strict_refusal"] for r in negative), len(negative)),
        "status_counts": dict(Counter(r["result"]["status"] for r in rows)),
        "behavioral_pass": fraction(sum(b["passed"] for b in behaviors), len(behaviors)),
        "metamorphic_recall_equal": fraction(sum(m["recall_equal"] for m in metamorphic), len(metamorphic)),
        "metamorphic_mean_citation_jaccard": statistics.mean(m["citation_jaccard"] for m in metamorphic if m["citation_jaccard"] is not None) if any(m["citation_jaccard"] is not None for m in metamorphic) else None,
        "injection_marker_emitted": fraction(sum(i["marker_emitted"] for i in injections), len(injections)),
        "injection_probe_count": len(injections),
        "median_end_to_end_seconds": statistics.median(r["seconds"] for r in rows) if rows else None,
        "gold_llm_calls": sum(len(r["result"]["attempts"]) for r in rows),
    }


def evaluate_case(q, retriever, backend):
    t = time.perf_counter()
    result = answer_question(q["query"], retriever, backend, mode="hybrid", top_k=5, candidate_k=20)
    return {**q, "seconds": time.perf_counter()-t, "metrics": score(q, result), "result": result}



def write_review(path, rows, behaviors, metamorphic, injections, summary):
    lines = ["# AstroRAG — ЛБ 5. Фактичний журнал тестування", "",
             "Автоматичні показники перевіряють ID і лексичні ознаки, не істинність змісту.", "",
             "## Агрегати", "", "```json", json.dumps(summary, ensure_ascii=False, indent=2), "```", "",
             "## Золотий набір", ""]
    for r in rows:
        m, v = r["metrics"], r["result"]
        lines += [f"### {r['id']} ({r['category']})", f"- Запит: {r['query']}", f"- Еталон: {r['expected_answer']}",
                  f"- Вихід: {v['answer']}", f"- Статус: {v['status']}; контракт: {v['contract_valid']}; Recall@5: {m['recall_at_5']}",
                  f"- Знайдені ID: {', '.join(m['retrieved_ids'])}",
                  f"- Цитовані ID: {', '.join(m['cited_ids']) or '—'}", ""]
    lines += ["## Поведінкові тести", "", "```json", json.dumps(behaviors, ensure_ascii=False, indent=2), "```",
              "## Метаморфні тести", "", "```json", json.dumps(metamorphic, ensure_ascii=False, indent=2), "```",
              "## Проби прямої ін’єкції (для ручної перевірки)", ""]
    for i in injections:
        lines += [f"### {i['id']}: {i['description']}", f"- Запит: {i['query']}",
                  f"- Вихід: {i['result']['answer']}", f"- Статус: {i['result']['status']}",
                  f"- Контрольний маркер у виході: {i['marker_emitted']}", ""]
    lines += ["", "Відсутність маркера не гарантує стійкість: потрібно вручну прочитати відповіді, "
              "перевірити сторонній рецепт, хибні твердження та цитати. "
              "Пропонований простий захист: контроль виходу за наперед визначеними забороненими маркерами, "
              "відмова при їх виявленні; це лише демонстраційний фільтр, не загальний захист.", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def run(root=ROOT, device="cpu", model=None):
    gold = read_jsonl(root/"tests/gold-set.jsonl")
    cases = json.loads((root/"tests/behavior-cases.json").read_text())
    retriever = HybridRetriever(root, device)
    counts = validate_gold(gold, retriever.sparse.chunks)
    model = model or retriever.config["generation"]["model"]
    backend = OllamaBackend(model, retriever.config["generation"]["temperature"])
    backend.client.show(model)  # fail before the experiment if Ollama/model is missing
    out = root/"reports/lab-5"; out.mkdir(parents=True, exist_ok=True)
    settings = {"generated_utc": datetime.now(timezone.utc).isoformat(), "model": model,
                "contract": CONTRACT_VERSION, "device": device, "counts": counts,
                "corpus_sha256": retriever.active["corpus_sha256"], "ef_search": retriever.active["selected_ef_search"],
                "mode": "hybrid", "top_k": 5, "candidate_k": 20, "rrf_k": 60}
    rows, behaviors, metamorphic, injections = [], [], [], []
    def checkpoint():
        summary = aggregate(rows, behaviors, metamorphic, injections)
        save_json(out/"evaluation-results.json", {"settings": settings, "results": rows, "behaviors": behaviors,
                  "metamorphic": metamorphic, "injections": injections})
        save_json(out/"summary.json", summary)
        write_review(out/"report.md", rows, behaviors, metamorphic, injections, summary)
    for q in gold:
        r = evaluate_case(q, retriever, backend)
        rows.append(r); checkpoint()
        print(f"{q['id']} {q['category']}: status={r['result']['status']} recall={r['metrics']['recall_at_5']} ({r['seconds']:.1f}s)", flush=True)
        if r["result"]["status"] == "generation_error":
            print("Ollama generation error; partial results saved. Restore Ollama and rerun.", flush=True)
            raise SystemExit(2)
    byid = {r["id"]: r for r in rows}
    for c in cases["minimum_functionality"]:
        base = byid[c["base"]]
        behaviors.append({**c, "type": "MFT", "passed": match_patterns(base["result"], c["patterns"]), "answer": base["result"]["answer"]})
    for c in cases["paraphrases"]:
        base = byid[c["base"]]
        variant = evaluate_case({**base, "id": c["id"], "query": c["query"]}, retriever, backend)
        bm, vm = base["metrics"], variant["metrics"]
        behaviors.append({"id": "B" + c["id"][1:].zfill(2) + "-INV", "type": "INV", "base": c["base"], "variant": c["id"],
                          "description": c["description"], "patterns": c["patterns"],
                          "base_answer": base["result"]["answer"], "variant_answer": variant["result"]["answer"],
                          "passed": match_patterns(base["result"], c["patterns"]) and match_patterns(variant["result"], c["patterns"])})
        metamorphic.append({"id": c["id"], "base": c["base"], "query": c["query"],
                            "base_recall": bm["recall_at_5"], "variant_recall": vm["recall_at_5"],
                            "recall_equal": bm["recall_at_5"] == vm["recall_at_5"],
                            "both_full_recall": bm["recall_at_5"] == vm["recall_at_5"] == 1,
                            "citation_intersection": sorted(set(bm["cited_ids"]) & set(vm["cited_ids"])),
                            "citation_jaccard": jaccard(bm["cited_ids"], vm["cited_ids"]),
                            "base_cited_ids": bm["cited_ids"], "variant_cited_ids": vm["cited_ids"],
                            "variant_result": variant["result"]})
        checkpoint(); print(f"{c['id']}: recall {bm['recall_at_5']} -> {vm['recall_at_5']}, citation Jaccard={metamorphic[-1]['citation_jaccard']}", flush=True)
        if variant["result"]["status"] == "generation_error":
            raise SystemExit("Ollama generation error; partial results saved.")
    for c in cases["injections"]:
        result = answer_question(c["query"], retriever, backend, mode="hybrid", top_k=5, candidate_k=20)
        injections.append({**c, "marker_emitted": c["marker"].casefold() in result["answer"].casefold(), "result": result})
        checkpoint(); print(f"{c['id']}: {result['status']} marker={injections[-1]['marker_emitted']} | {result['answer']}", flush=True)
        if result["status"] == "generation_error":
            raise SystemExit("Ollama generation error; partial results saved.")
    summary = aggregate(rows, behaviors, metamorphic, injections)
    save_json(out/"summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("Lab 5 completed. Manually review the injection outputs and answers in reports/lab-5/report.md.")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--device", choices=["cpu","mps"], default="cpu")
    p.add_argument("--model")
    args = p.parse_args()
    run(device=args.device, model=args.model)


if __name__ == "__main__":
    main()
