import unittest
from src.ingestion.pipeline import clean_text, clean_title, clean_document, chunk_document, make_pair, year_ranges
from datetime import date

class IngestionTest(unittest.TestCase):
    def test_html(self):
        self.assertEqual(clean_text("<p>Moon &amp; Sun</p><div>Stars</div><script>bad</script>"), "Moon & Sun Stars")
    def test_unicode(self):
        self.assertEqual(clean_text("Cafe\u0301    α\n β"), "Café α β")
    def test_title_preserves_symbols(self):
        self.assertEqual(clean_title("x &lt; y"), "x < y")
    def test_short(self):
        self.assertIsNone(clean_document({"question_html":"<p>Hi</p>","answer_html":"yes","title":"Short"}))
    def test_valid_clean(self):
        r=clean_document({"question_html":"<p>"+"a "*70+"</p>","answer_html":"<b>Answer</b>","title":"Title","doc_id":"q1"})
        self.assertIsNotNone(r);self.assertNotIn("question_html",r);self.assertIn("Answer",r["text"])
    def test_chunk_boundaries(self):
        doc={"doc_id":"q1", "text":" ".join(f"w{i}" for i in range(500))}
        result=chunk_document(doc,250,40)
        self.assertEqual([c["word_count"] for c in result],[250,250,80])
        self.assertEqual(result[0]["text"].split()[-40:],result[1]["text"].split()[:40])
        self.assertEqual(result[-1]["end_word"],500)
        self.assertEqual(result[1]["chunk_id"],"q1-c0001")
    def test_single_chunk(self):
        self.assertEqual(len(chunk_document({"doc_id":"q2","text":"one two"},250,40)),1)
    def test_pair_license(self):
        common={"body":"text","creation_date":10,"content_license":"CC BY-SA 4.0","owner":{"display_name":"Author"}}
        q={**common,"question_id":2,"accepted_answer_id":3,"score":2,"title":"Title","link":"https://example.org/q"}
        a={**common,"question_id":2,"answer_id":3,"is_accepted":True}
        self.assertIsNotNone(make_pair(q,a,1,20,1))
        self.assertIsNone(make_pair(q,{**a,"content_license":"CC BY-SA 3.0"},1,20,1))
        self.assertIsNone(make_pair(q,{**a,"is_accepted":False},1,20,1))
    def test_ranges(self):
        self.assertEqual(list(year_ranges(date(2018,5,2),date(2019,3,1))),
                         [(date(2019,1,1),date(2019,3,1)),(date(2018,5,2),date(2018,12,31))])
if __name__=="__main__":
    unittest.main()
