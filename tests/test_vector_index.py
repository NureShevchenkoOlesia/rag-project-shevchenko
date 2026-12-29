import json
import tempfile
import unittest
from pathlib import Path
from importlib.util import find_spec
from src.embeddings.vector_index import (split_for_model, chroma_metadata, metrics,
        choose_best, read_jsonl, sha_text, make_collection, retrieve, Encoder)

class FakeTokenizer:
    def encode(self, text, **kwargs):
        return list(range(len(text.split()) + 2))
    def num_special_tokens_to_add(self, **kwargs):
        return 2

class VectorIndexTests(unittest.TestCase):
    def test_split_preserves_words(self):
        text = "one two three four five six seven eight nine"
        parts = split_for_model(text, FakeTokenizer(), 5)
        self.assertEqual(" ".join(p for p, n in parts), text)
        self.assertTrue(all(n <= 3 for p,n in parts))
        self.assertEqual(sum(n for _,n in parts), 9)
    def test_oversized_unbroken_word(self):
        class CharTokenizer(FakeTokenizer):
            def encode(self, text, **kwargs):
                return list(range(len(text) + 2))
        text = "{}^_" * 300
        parts = split_for_model(text, CharTokenizer(), 256)
        self.assertGreater(len(parts), 1)
        self.assertEqual("".join(p for p, _ in parts), text)
        self.assertTrue(all(n + 2 <= 256 for _, n in parts))

    def test_short_text(self):
        self.assertEqual(split_for_model("one two", FakeTokenizer(), 5), [("one two", 2)])
    def test_empty_text(self):
        with self.assertRaises(ValueError):
            split_for_model(" ", FakeTokenizer(), 5)
    @unittest.skipUnless(find_spec("numpy"), "numpy not installed")
    def test_weighted_model_pooling(self):
        import numpy as np
        class FakeModel:
            tokenizer = FakeTokenizer()
            def encode(self, pieces, **kwargs):
                return np.array([[1., 0.] if p.startswith("one") else [0., 1.] for p in pieces])
        e = Encoder.__new__(Encoder)
        e.model, e.limit, e.dimension, e.batch_size = FakeModel(), 5, 2, 8
        vectors, m = e.encode(["one two three four five six", "one two"])
        np.testing.assert_allclose(vectors[0], [2**-.5, 2**-.5], atol=1e-6)
        np.testing.assert_allclose(vectors[1], [1., 0.], atol=1e-6)
        self.assertEqual(m, {"segments":3, "split_texts":1})
    def test_metadata_lossless(self):
        chunk = {"chunk_id":"abc", "title":"x", "tags":["a","b"], "author":{"name":"Ada"},
                 "date":None,"text":"hello","question_score":1}
        m = chroma_metadata(chunk)
        self.assertEqual(json.loads(m["metadata_json"]), {k:v for k,v in chunk.items() if k!="text"})
        self.assertEqual(m["question_score"], 1)
    def test_recall(self):
        m = metrics(["a","b","c"], [["a"],["x","y","z","w","q","b"],["z"]])
        self.assertAlmostEqual(m["recall_at_5"], 1/3)
        self.assertAlmostEqual(m["recall_at_10"], 2/3)
        self.assertEqual(m["ranks"], [1,6,None])
    def test_empty_eval(self):
        with self.assertRaises(ValueError):
            metrics([], [])
    def test_best(self):
        e = [{"ef_search":10,"recall_at_5":0.5,"recall_at_10":0.9},
             {"ef_search":50,"recall_at_5":0.7,"recall_at_10":0.9},
             {"ef_search":100,"recall_at_5":0.7,"recall_at_10":0.9}]
        self.assertEqual(choose_best(e)["ef_search"],50)
    def test_eval_structure(self):
        rows = read_jsonl(Path(__file__).parent/"eval-set.jsonl")
        self.assertEqual(len(rows),20)
        self.assertEqual(len({e["query_id"] for e in rows}),20)
        self.assertTrue(all(len(e["chunk_sha256"])==64 and e["rationale"] for e in rows))
    @unittest.skipUnless(find_spec("chromadb") and find_spec("numpy"), "Chroma/numpy not installed")
    def test_chroma_real_roundtrip(self):
        import numpy as np
        import chromadb
        chunks = [{"chunk_id":f"chunk-{i}", "text":f"text {i}", "author":{"id":i}} for i in range(12)]
        vectors = np.eye(12, dtype=np.float32)
        with tempfile.TemporaryDirectory() as tmp:
            client, col = make_collection(Path(tmp), chunks, vectors, 10)
            r = retrieve(col, vectors[3], 5)
            self.assertEqual(r[0]["chunk_id"],"chunk-3")
            self.assertAlmostEqual(r[0]["similarity"],1.0,places=5)
            self.assertEqual(r[0]["metadata"]["author"],{"id":3})
            self.assertEqual(col.count(),12)

if __name__ == "__main__":
    unittest.main()
