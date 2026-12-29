# traceable-rag-eval

A zero-dependency Python evaluation and diagnostic toolkit for **Traceable Industrial / Technical Manual RAG** systems.

In engineering troubleshooting (equipment manuals, SOPs, process specs), standard QA accuracy is not enough — models routinely **hallucinate non-existent clause IDs**, **misattribute quotes**, **ignore operating preconditions** (equipment model / temperature / version), or **confidently answer out-of-scope questions** when retrieval misses. `traceable-rag-eval` evaluates and diagnoses these exact failure modes.

## Key Capabilities

1. **Precondition-Preserving Chunker (`chunker.py`)**: Splits hierarchical Markdown manuals while attaching full `section_path`, extracted applicability metadata (`model`, `range`, `revision`), and deterministic SHA-256 `chunk_id` hashes so chunks never lose critical constraints.
2. **Technical-Code-Aware BM25 Retriever (`retriever.py`)**: Pure-Python Okapi BM25 supporting CJK + hyphenated/underscored engineering codes (`E-204`, `CHM-300`, `VDD_3V3`) with optional metadata filtering.
3. **Hard Citation & Quote Grounding Verifier (`citation_checker.py`)**:
   - Flags **phantom citations** (`[chunk_id]` absent from retrieved context or corpus);
   - Verifies **verbatim / token-overlap quote grounding** inside the exact cited chunk (catches misattributed quotes);
   - Detects **precondition mismatches** between query context and cited chunks.
4. **Abstention & 3-Stage Failure Attribution (`metrics.py`)**:
   - Computes Chunk $F_\beta$ ($\beta=2$), Citation Precision, Quote Faithfulness, Answerable Pass Rate, and **Unanswerable Abstention Accuracy**;
   - Automatically attributes every failure to `RETRIEVAL_MISS`, `HALLUCINATED_CITATION`, `UNGROUNDED_QUOTE`, `FALSE_ANSWER_ON_UNANSWERABLE`, `OVER_REFUSAL`, or `WRONG_ANSWER`.

## Quick Start

```bash
# 1. Run all unit tests (Python 3.10+ stdlib only, zero external installs)
python -m unittest discover -s tests -v

# 2. Run the side-by-side Baseline vs. Grounded RAG evaluation demo
python scripts/run_eval_demo.py
```

## Example Output (`run_eval_demo.py`)

Evaluates a synthetic industrial troubleshooting manual (`examples/sample_manual.md`, 10 queries: 6 answerable + 4 unanswerable/out-of-spec) comparing an ungrounded baseline against a citation-enforced traceable pipeline:

| Metric | Baseline RAG | Traceable RAG |
|---|---:|---:|
| Chunk Retrieval $F_2$ | 0.655 | 1.000 |
| Citation Precision | 0.833 | 1.000 |
| Quote Faithfulness | 0.667 | 1.000 |
| Answerable Pass Rate | 50.0% | 100.0% |
| **Unanswerable Abstention Acc** | **25.0%** | **100.0%** |

Failure attribution on Baseline RAG: `HALLUCINATED_CITATION: 2`, `FALSE_ANSWER_ON_UNANSWERABLE: 2`, `UNGROUNDED_QUOTE: 1`, `RETRIEVAL_MISS: 1`.

## Project Structure

```text
traceable-rag-eval/
├── traceable_rag/
│   ├── __init__.py
│   ├── chunker.py           # Hierarchy & precondition-preserving manual chunker
│   ├── retriever.py         # Technical-code-aware Okapi BM25 retriever
│   ├── citation_checker.py  # Hard chunk ID & quote grounding verifier
│   └── metrics.py           # F_beta, abstention, and 3-stage failure attribution
├── examples/
│   ├── sample_manual.md
│   ├── eval_dataset.jsonl
│   └── sample_predictions.jsonl
├── scripts/
│   └── run_eval_demo.py
├── tests/
│   └── test_traceable_rag.py
├── pyproject.toml
├── LICENSE
└── README.md
```

## License

MIT License. See [LICENSE](LICENSE).
