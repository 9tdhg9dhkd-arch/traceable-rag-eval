# traceable-rag-eval

面向**工业设备手册与技术规范可追溯 RAG** 的零依赖 Python 评测与失败归因诊断工具包。

在工业故障排查、工艺规范查询等高严谨场景中，普通问答准确率远远不够——模型经常出现**编造不存在的条款编号**、**张冠李戴编造原文引句**、**忽略设备型号/温度/版本前置条件**，或者在**手册未覆盖时依然自信胡说**等问题。本工具包专门围绕这些核心风险构建硬校验与评测闭环。

## 核心能力

1. **保留前置条件的层级手册切分器（`chunker.py`）**：按 Markdown 标题层级切分技术手册，自动为每个片段保留完整 `section_path`、提取适用型号/温度范围/版本等前置条件元数据，并计算确定性内容 SHA-256 哈希，避免切分后丢失关键约束。
2. **面向工程代码的 BM25 检索器（`retriever.py`）**：纯 Python 实现 Okapi BM25，支持保留连字符/下划线告警与器件编码（如 `E-204`、`ETCH-X300`、`VDD_3V3`）以及中文字符分词，支持按设备型号等元数据预过滤。
3. **硬引用与原文引句忠实度校验器（`citation_checker.py`）**：
   - 自动识别**幻觉编号（Phantom ID）**与**未召回越权引用**；
   - 在被引用片段内部逐条核验引句是否存在（精确匹配 / 高阈值词重叠），拦住编造引用；
   - 为每条回答输出精确的 Citation Precision 与 Quote Faithfulness。
4. **拒答准确率与三段式失败归因（`metrics.py`）**：
   - 一键计算 Chunk 检索 $F_\beta$（$\beta=2$）、引用精确率、引句忠实度、可答题通过率，以及专门针对手册未覆盖/超型号问题的**拒答准确率（Abstention Accuracy）**；
   - 自动将每条错例归因到 `RETRIEVAL_MISS`、`HALLUCINATED_CITATION`、`UNGROUNDED_QUOTE`、`FALSE_ANSWER_ON_UNANSWERABLE`、`OVER_REFUSAL` 或 `WRONG_ANSWER`。

## 快速开始

```bash
# 1. 运行全部单元测试（仅需 Python 3.10+ 标准库，零外部依赖）
python -m unittest discover -s tests -v

# 2. 运行 Baseline RAG vs. Traceable RAG 端到端对比评测演示
python scripts/run_eval_demo.py
```

## 示例评测输出（`run_eval_demo.py`）

基于合成工业设备维护手册（`examples/sample_manual.md`，10 道评测题：6 道手册可答 + 4 道超范围/未覆盖必拒答题），对比未加引用约束的 Baseline 与可追溯 RAG：

| 指标 | Baseline RAG | Traceable RAG |
|---|---:|---:|
| Chunk 检索 $F_2$ | 0.655 | 1.000 |
| 引用精确率（Citation Precision） | 0.833 | 1.000 |
| 引句忠实度（Quote Faithfulness） | 0.667 | 1.000 |
| 可答题通过率（Answerable Pass Rate） | 50.0% | 100.0% |
| **不可答题拒答准确率（Abstention Acc）** | **25.0%** | **100.0%** |

Baseline RAG 失败归因：`HALLUCINATED_CITATION: 2`、`FALSE_ANSWER_ON_UNANSWERABLE: 2`、`UNGROUNDED_QUOTE: 1`、`RETRIEVAL_MISS: 1`。

## 目录结构

```text
traceable-rag-eval/
├── traceable_rag/
│   ├── __init__.py
│   ├── chunker.py           # 保留章节层级与前置条件的手册切分器
│   ├── retriever.py         # 工程编码友好的纯 Python Okapi BM25 检索器
│   ├── citation_checker.py  # 硬引用编号与原文引句忠实度校验器
│   └── metrics.py           # F_beta、拒答准确率与三段式失败归因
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

## 开源协议

MIT License，详见 [LICENSE](LICENSE)。
