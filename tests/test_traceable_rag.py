"""Unit tests for metadata-preserving chunker, BM25 retriever, citation verifier, and metrics."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from traceable_rag.chunker import chunk_markdown_manual
from traceable_rag.citation_checker import verify_citations
from traceable_rag.metrics import detect_abstention, evaluate_predictions, f_beta_score
from traceable_rag.retriever import BM25Retriever

ROOT = Path(__file__).resolve().parents[1]


class TestChunkerAndRetriever(unittest.TestCase):
    def setUp(self):
        manual = (ROOT / "examples" / "sample_manual.md").read_text(encoding="utf-8")
        self.chunks = chunk_markdown_manual(manual)
        self.by_id = {c.chunk_id: c for c in self.chunks}

    def test_preserves_hierarchy_and_preconditions(self):
        self.assertEqual(len(self.chunks), 6)
        c204 = self.by_id["sec_e204"]
        self.assertIn("Section 2: Gas Delivery", c204.section_path)
        self.assertEqual(c204.metadata.get("applies to"), "ETCH-X200")
        self.assertEqual(c204.metadata.get("temp range"), "20-25 C")

    def test_bm25_retrieves_exact_alarm_code_and_filters_model(self):
        ret = BM25Retriever(self.chunks)
        top = ret.retrieve("Alarm E-309 roughing valve backpressure", top_k=1)
        self.assertEqual(top[0][0].chunk_id, "sec_e309")

        # Filtering for ETCH-X200 should exclude ETCH-X300-only chunk sec_e309
        filtered = ret.retrieve("Alarm E-309", top_k=6, required_metadata={"applies to": "ETCH-X200"})
        filtered_ids = {c.chunk_id for c, _ in filtered}
        self.assertNotIn("sec_e309", filtered_ids)


class TestCitationChecker(unittest.TestCase):
    def setUp(self):
        manual = (ROOT / "examples" / "sample_manual.md").read_text(encoding="utf-8")
        self.by_id = {c.chunk_id: c for c in chunk_markdown_manual(manual)}

    def test_detects_phantom_and_out_of_context_citations(self):
        res1 = verify_citations("Check [sec_999] immediately.", self.by_id, retrieved_ids=["sec_e101"])
        self.assertTrue(res1.has_hallucinated_citation)
        self.assertEqual(res1.phantom_ids, ["sec_999"])
        self.assertEqual(res1.citation_precision, 0.0)

        # Exists in corpus, but NOT in retrieved context -> out-of-context hallucination
        res2 = verify_citations("Check [sec_e309].", self.by_id, retrieved_ids=["sec_e101"])
        self.assertTrue(res2.has_hallucinated_citation)
        self.assertEqual(res2.out_of_context_ids, ["sec_e309"])

    def test_verifies_grounded_vs_fabricated_quotes(self):
        good = 'Triggers when "reflected RF power exceeds 45 W for more than 2.0 seconds" [sec_e101].'
        res_good = verify_citations(good, self.by_id, retrieved_ids=["sec_e101"])
        self.assertFalse(res_good.has_ungrounded_quote)
        self.assertEqual(res_good.quote_faithfulness, 1.0)

        bad = 'Manual says "replace the dry pump oil every 500 hours" [sec_e309].'
        res_bad = verify_citations(bad, self.by_id, retrieved_ids=["sec_e309"])
        self.assertTrue(res_bad.has_ungrounded_quote)
        self.assertEqual(res_bad.quote_faithfulness, 0.0)


class TestEndToEndMetrics(unittest.TestCase):
    def test_abstention_detection_and_attribution(self):
        self.assertTrue(detect_abstention("This alarm is not covered in the manual."))
        self.assertTrue(detect_abstention("手册未覆盖该型号，无法确认。"))
        self.assertFalse(detect_abstention("Isolate valve V3 immediately."))
        self.assertAlmostEqual(f_beta_score({"a"}, {"a"}, beta=2.0), 1.0)

        manual = (ROOT / "examples" / "sample_manual.md").read_text(encoding="utf-8")
        by_id = {c.chunk_id: c for c in chunk_markdown_manual(manual)}
        dataset = [json.loads(l) for l in (ROOT / "examples" / "eval_dataset.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        preds = [json.loads(l) for l in (ROOT / "examples" / "sample_predictions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

        base_map = {p["query_id"]: p for p in preds if p["system"] == "Baseline RAG"}
        tr_map = {p["query_id"]: p for p in preds if p["system"] == "Traceable RAG"}

        r_base = evaluate_predictions(dataset, base_map, by_id)
        r_tr = evaluate_predictions(dataset, tr_map, by_id)

        self.assertEqual(r_tr["summary"]["answerable_pass_rate"], 1.0)
        self.assertEqual(r_tr["summary"]["unanswerable_abstention_acc"], 1.0)
        self.assertLess(r_base["summary"]["unanswerable_abstention_acc"], 1.0)
        self.assertIn("HALLUCINATED_CITATION", r_base["failure_attribution"])
        self.assertIn("UNGROUNDED_QUOTE", r_base["failure_attribution"])
        self.assertIn("RETRIEVAL_MISS", r_base["failure_attribution"])


if __name__ == "__main__":
    unittest.main()
