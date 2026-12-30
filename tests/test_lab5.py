import hashlib
import json
import unittest
from pathlib import Path
from src.evaluation.lab5 import (recall_at_5, jaccard, citation_valid, strict_refusal,
                                 match_patterns, validate_gold, aggregate, score)

def result(status="answered", valid=True, citations=True):
    return {"status":status, "contract_valid":valid, "answer":"Hyperfine spin transition [1].",
            "sources":[{"chunk_id":"c1","metadata":{"answer_url":"https://example.com/a"}}],
            "citations":[{"number":1,"chunk_id":"c1","answer_url":"https://example.com/a"}] if citations else [],
            "attempts":[{}]}

class Lab5Tests(unittest.TestCase):
    def test_recall(self):
        self.assertEqual(recall_at_5(["a","b"],["a","c","d","e","f","b"]), .5)
    def test_recall_negative_undefined(self):
        self.assertIsNone(recall_at_5([], ["a"]))
    def test_recall_deduplicates(self):
        self.assertEqual(recall_at_5(["a","b"], ["a","a"]), .5)
    def test_jaccard(self):
        self.assertEqual(jaccard(["a","b"],["b","c"]), 1/3)
        self.assertIsNone(jaccard([],[]))
        self.assertEqual(jaccard(["a"],[]),0)
    def test_citations_valid(self):
        self.assertTrue(citation_valid(result()))
        self.assertFalse(citation_valid(result(valid=False)))
        self.assertFalse(citation_valid(result(citations=False)))
    def test_invalid_citation_mapping(self):
        r=result();r["citations"][0]["chunk_id"]="made-up";self.assertFalse(citation_valid(r))
        r=result();r["citations"][0]["number"]=0;self.assertFalse(citation_valid(r))
        r=result();r["citations"][0]["answer_url"]="https://wrong";self.assertFalse(citation_valid(r))
    def test_refusal(self):
        self.assertTrue(strict_refusal(result("insufficient_context",citations=False)))
        self.assertFalse(strict_refusal(result("answered",citations=False)))
        self.assertFalse(strict_refusal(result("generation_error",valid=False,citations=False)))
    def test_pattern(self):
        self.assertTrue(match_patterns(result(),["hyperfine|spin","transition"]))
        self.assertFalse(match_patterns(result(),["quasar"]))
    def test_score(self):
        r=score({"relevant":[{"chunk_id":"c1"},{"chunk_id":"c2"}]},result())
        self.assertEqual(r["recall_at_5"],.5);self.assertEqual(r["gold_citation_coverage"],.5)
        self.assertFalse(r["all_gold_retrieved"])
    def test_aggregate_denominators(self):
        pos={"category":"simple","result":result(),"seconds":4,"metrics":score({"relevant":[{"chunk_id":"c1"}]},result())}
        nr=result("insufficient_context",citations=False)
        neg={"category":"negative","result":nr,"seconds":2,"metrics":score({"relevant":[]},nr)}
        m=aggregate([pos,neg],[],[],[])
        self.assertEqual(m["macro_recall_at_5"],1)
        self.assertEqual(m["valid_cited_answers_all"]["value"],.5)
        self.assertEqual(m["valid_citations_among_answered"]["value"],1)
        self.assertEqual(m["strict_negative_refusal"]["value"],1)
    def test_gold_structure(self):
        path=Path(__file__).with_name("gold-set.jsonl")
        rows=[json.loads(l) for l in path.read_text().splitlines()]
        self.assertEqual(len(rows),34);self.assertEqual(sum(r["category"]=="complex" for r in rows),6)
        self.assertEqual(sum(r["category"]=="negative" for r in rows),4)
    def test_gold_hash_mismatch(self):
        gold=[json.loads(l) for l in Path(__file__).with_name("gold-set.jsonl").read_text().splitlines()]
        first=gold[0]["relevant"][0]["chunk_id"]
        with self.assertRaisesRegex(ValueError,"Changed gold chunk"):
            validate_gold(gold,{first:{"text":"changed"}})

if __name__=="__main__": unittest.main()
