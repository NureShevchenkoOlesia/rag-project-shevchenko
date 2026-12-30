import json
import math
import unittest

from src.retrieval.hybrid import BM25, reciprocal_rank_fusion, tokenize
from src.generation.grounded import (ABSTENTION, ContractError, generate, parse_response,
                                     make_prompt)
from src.rag import answer_question


def row(cid, text="hydrogen emission", **scores):
    return {"chunk_id": cid, "text": text,
            "metadata": {"title": f"Title {cid}", "answer_url": f"https://example.com/{cid}"}, **scores}


def raw(text="Hydrogen emits radiation.", sources=None):
    return json.dumps({"claims": [{"text": text, "sources": [1] if sources is None else sources}]})


class FakeBackend:
    def __init__(self, *responses):
        self.responses, self.calls = iter(responses), []

    def __call__(self, messages):
        self.calls.append(messages)
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response if isinstance(response, tuple) else (response, "stop")


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.bm = BM25([{"chunk_id": "a", "text": "hydrogen hydrogen"},
                        {"chunk_id": "b", "text": "hydrogen galaxy"},
                        {"chunk_id": "c", "text": "galaxy galaxy"}])

    def test_tokenization(self):
        self.assertEqual(tokenize("HＩ 21-cm Earthshine!"), ["hi", "21", "cm", "earthshine"])

    def test_bm25_ranks(self):
        hits = self.bm.search("HYDROGEN")
        self.assertEqual([h["chunk_id"] for h in hits], ["a", "b"])
        self.assertAlmostEqual(hits[0]["bm25_score"], math.log1p(1.5/2.5)*5/3.5)
        self.assertEqual(hits[0]["text"], "hydrogen hydrogen")

    def test_unknown_no_fake_hits(self):
        self.assertEqual(self.bm.search("quasar"), [])
        self.assertEqual(self.bm.search("..."), [])

    def test_bm25_query_duplicates(self):
        self.assertEqual(self.bm.search("hydrogen"), self.bm.search("hydrogen hydrogen"))

    def test_ties_deterministic(self):
        bm = BM25([{"chunk_id": "b", "text": "sun"}, {"chunk_id": "a", "text": "sun"}])
        self.assertEqual([h["chunk_id"] for h in bm.search("sun")], ["a", "b"])

    def test_rrf_intersection(self):
        dense = [row("a", similarity=.9), row("b", similarity=.8)]
        sparse = [row("c", bm25_score=100), row("b", bm25_score=1)]
        hits = reciprocal_rank_fusion(dense, sparse)
        self.assertEqual([h["chunk_id"] for h in hits], ["b", "a", "c"])
        self.assertAlmostEqual(hits[0]["rrf_score"], 2/62)
        self.assertEqual((hits[0]["dense_rank"], hits[0]["bm25_rank"]), (2, 2))
        self.assertIsNone(hits[1]["bm25_rank"])
        self.assertIsNone(hits[2]["similarity"])

    def test_rrf_empty_branch(self):
        self.assertEqual(reciprocal_rank_fusion([], [row("a", bm25_score=5)])[0]["rrf_score"], 1/61)

    def test_rrf_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            reciprocal_rank_fusion([row("a", similarity=.9)]*2, [])


class GenerationTests(unittest.TestCase):
    def setUp(self):
        self.sources = [row("a"), row("b")]

    def test_prompt_keeps_source_data(self):
        p = json.loads(make_prompt("question?", self.sources))
        self.assertEqual(p["question"], "question?")
        self.assertEqual(p["sources"][1]["number"], 2)
        self.assertEqual(p["sources"][1]["chunk_id"], "b")

    def test_valid_answer_mapping(self):
        payload = {"claims": [{"text": "First.", "sources": [2, 1]},
                              {"text": "Second.", "sources": [2]}]}
        r = parse_response(json.dumps(payload), self.sources)
        self.assertEqual([c["chunk_id"] for c in r["citations"]], ["b", "a"])
        self.assertEqual(r["answer"], "First. [2] [1] Second. [2]")

    def test_invalid_contract(self):
        for value in [raw("Fake.", [3]), raw("Fake.", [0]), raw("Fake.", [True]),
                      raw("No source.", []), raw("Fake [1].", [1]), raw("Fake.", [1, 1]),
                      raw("Fake.", ["1"]), raw("Fake astronomy-q5-c0000.", [1]),
                      raw("Fake https://example.com.", [1]), raw(" ", [1]), "not JSON",
                      '{"claims":[],"claims":[]}', '{"claims":[{"text":"x"}]}',
                      '{"claims":null}', '{"claims":[],"answer":"fake"}',
                      '{"claims":[{"text":"x","sources":1}]}']:
            with self.subTest(value=value), self.assertRaises(ContractError):
                parse_response(value, self.sources)

    def test_abstention(self):
        r = parse_response('{"claims":[]}', self.sources)
        self.assertEqual(r["citations"], [])
        self.assertEqual(r["answer"], ABSTENTION)
        self.assertEqual(r["status"], "insufficient_context")

    def test_retry(self):
        backend = FakeBackend(raw("Fake.", [6]), raw())
        result = generate("question", self.sources, backend)
        self.assertTrue(result["contract_valid"])
        self.assertEqual(len(backend.calls), 2)
        self.assertIn("failed validation", backend.calls[1][-1]["content"])

    def test_missing_source_not_autocited(self):
        with self.assertRaises(ContractError):
            parse_response(raw("An uncited claim.", []), self.sources)

    def test_claim_limit(self):
        with self.assertRaises(ContractError):
            parse_response(json.dumps({"claims": [{"text": "x", "sources": [1]}]*4}), self.sources)

    def test_retry_exhausted(self):
        backend = FakeBackend("bad", "still bad")
        r = generate("question", self.sources, backend)
        self.assertEqual(r["status"], "invalid_output")
        self.assertFalse(r["contract_valid"])
        self.assertEqual(r["citations"], [])
        self.assertEqual(len(r["attempts"]), 2)

    def test_length_retry(self):
        backend = FakeBackend((raw(), "length"), raw())
        self.assertEqual(len(generate("question", self.sources, backend)["attempts"]), 2)

    def test_first_attempt_success(self):
        backend = FakeBackend(raw())
        self.assertEqual(len(generate("question", self.sources, backend)["attempts"]), 1)

    def test_transport_error_not_abstention(self):
        backend = FakeBackend(ConnectionError("offline"))
        self.assertEqual(generate("question", self.sources, backend)["status"], "generation_error")
        self.assertEqual(len(backend.calls), 1)

    def test_duplicate_sources(self):
        with self.assertRaises(ValueError):
            generate("question", [self.sources[0]]*2, FakeBackend())


class PipelineTests(unittest.TestCase):
    def test_end_to_end_with_fake_backend(self):
        class Stub:
            def search(self, query, top_k, candidate_k, mode):
                return [row("a"), row("b"), row("c")]
        result = answer_question("question?", Stub(), FakeBackend(raw()))
        self.assertEqual(result["citations"][0]["chunk_id"], "a")
        self.assertEqual(result["mode"], "hybrid")
        self.assertTrue(result["contract_valid"])

    def test_empty_retrieval_abstention_no_llm(self):
        class Stub:
            def search(self, *args):
                return []
        backend = FakeBackend()
        r = answer_question("unrelated", Stub(), backend)
        self.assertEqual(r["status"], "insufficient_context")
        self.assertEqual(backend.calls, [])
        self.assertTrue(r["contract_valid"])


if __name__ == "__main__":
    unittest.main()
