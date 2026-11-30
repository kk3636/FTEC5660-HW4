# Homework 4 solution

## 1. Overview

This project implements a retrieval-augmented generation (RAG) system for financial documents, including annual reports, earnings calls, and equity research reports.

The system combines structured table extraction, document chunking, metadata-aware BM25 retrieval, financial query processing, metric-aware reranking, company coverage, and metadata-based abstention.

On the public test set of 40 documents and 60 questions, the final implementation achieves:

- Table extraction: 100%
- Document chunking validity: 100%
- Query parsing score: 99.4%
- Retrieval Recall@5: 100%
- Answer accuracy: 100%
- Answerable question retention: 100%
- Unanswerable question rejection: 71.43%
- Estimated score for Tasks 1–4: 72.09/75

These results are measured on the public test set and do not guarantee equivalent performance on the private test set.

## 2. Installation and Usage

Install the required dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Configure the DeepSeek API key locally in a `.env` file.

Run the final implementation:

```bash
python3 hw4.py --data-folder public_test
```

Run the cumulative ablation experiments:

```bash
python3 ablation.py
```

Run an individual experiment, for example V5:

```bash
python3 ablation.py --stage 5
```

Regenerate the experiment summary:

```bash
python3 ablation.py --summary
```

The experiment results and evaluation logs are stored in `experiments/ablation/`.

## 3. RAG Pipeline

```mermaid
flowchart TD
    A[HTML Financial Documents] --> B[Structured Table Extraction]
    B --> C[Document Chunking and Metadata]
    C --> D[BM25 Index]

    E[User Question] --> F[LLM Query Parsing]
    F --> G{Company Supported?}
    G -->|No| N[Empty Retrieval]
    G -->|Yes| H[Query Cleaning and Tokenization]

    H --> I[Metadata Candidate Filtering]
    D --> I
    I --> J{Candidates Available?}
    J -->|No| N
    J -->|Yes| K[Metric-aware Reranking]
    K --> L[Company Coverage and Top-5 Selection]
    L -->|Insufficient Company Coverage| N
    L -->|Valid Evidence| M[Retrieved Chunks]
    M --> O[Fixed Generator]
    N --> O
    O --> P[Final Answer or NOT_FOUND]
```

*Figure 1. Architecture of the proposed financial document RAG system.*

Figure 1 illustrates the document processing and query processing branches of the system. HTML documents are transformed into structured textual chunks and indexed using BM25. User questions are parsed into company, fiscal year, and document type constraints. The retrieval module combines metadata filtering with lexical relevance and financial metric matching. Company coverage is considered for comparison questions, while unsupported queries may return an empty retrieval result. The retrieved evidence is passed to the original fixed generator.

## 4. Component Design

### 4.1 Structured Table Extraction

Financial tables contain important relationships between row labels, column headers, fiscal years, and numerical values. Simply removing HTML tags may destroy these relationships.

The `table_to_text` function converts each table into readable textual rows while preserving captions, financial metric labels, column headers, and values.

This representation is designed to improve the interpretability of financial evidence without requiring an LLM.

### 4.2 Document Chunking and Metadata

The `chunk_document` function removes irrelevant HTML elements, converts financial tables into text, and extracts document metadata.

Each chunk contains four metadata fields:

- Source
- Company
- Fiscal year
- Document type

The final implementation uses recursive character-based splitting with a chunk size of 1,400 characters and an overlap of 150 characters. Newline boundaries are preferred to preserve meaningful textual structure.

### 4.3 Query Parsing and Metadata Filtering

The `parse_query` function identifies the companies, fiscal year, and document type requested by the user.

Metadata filtering reduces irrelevant candidates before final ranking. The implementation also allows appropriate year ranges because financial reports may contain historical comparisons and future forecasts.

This component is particularly important when multiple companies have similar financial terminology.

### 4.4 Tokenization and Query Cleaning

The tokenizer normalizes text, possessive endings, fiscal year expressions, and numerical formatting.

Query cleaning removes company names, common question words, and other low-information tokens after metadata constraints have been identified.

This allows BM25 to focus more directly on financial metrics rather than repeatedly matching company names and generic financial vocabulary.

### 4.5 Company Coverage

Comparison questions may require evidence from multiple companies.

The retrieval system attempts to select at least one relevant chunk for each requested company before filling the remaining retrieval slots according to relevance.

This design aims to prevent a single company from dominating the retrieved context.

### 4.6 Metric-aware Reranking

The final ranking score combines the original BM25 score with an additional financial metric matching score.

The additional score considers:

- Query token coverage in financial row labels.
- The presence of numerical values.
- The presence of the requested fiscal year.

This mechanism is intended to prioritize chunks containing directly relevant financial evidence.

### 4.7 Metadata-based Abstention

The system returns an empty retrieval result when the requested company is unsupported, no suitable metadata candidates exist, or the required company coverage cannot be satisfied.

This mechanism reduces the risk of generating answers from unrelated documents.

The fixed generator remains unchanged throughout the implementation.

## 5. Ablation Study

### 5.1 Experimental Setup

All experiments use the same public dataset containing 40 financial documents and 60 questions, including 46 answerable questions and 14 unanswerable questions.

A cumulative ablation approach is adopted. Starting from a naive RAG baseline, each successive variant introduces one additional pipeline component or replaces one existing component.

The original fixed generator and official evaluation procedure are used across all variants.

The baseline uses raw HTML text, recursive character splitting with a 1,500-character limit and 200-character overlap, lowercase whitespace tokenization, and global BM25 Top-5 retrieval. It does not use query parsing or abstention.

The original document processing function is reused to obtain metadata in the baseline, but its structured textual output is not used for retrieval.

Before V8, empty metadata candidate sets fall back to global retrieval rather than triggering abstention.

### 5.2 Experimental Results

| Version | Component introduced | Recall@5 (%) | Accuracy (%) | Retained (%) | Rejected (%) | Time (s) | Cost (USD) |
|---|---|---:|---:|---:|---:|---:|---:|
| B0 | Naive RAG | 28.26 | 46.67 | 100 | 0 | 12.7 | 0.0167 |
| V1 | Structured table extraction | 26.09 | 41.67 | 100 | 0 | 13.0 | 0.0166 |
| V2 | Improved chunking | 28.26 | 45.00 | 100 | 0 | 11.3 | 0.0179 |
| V3 | Metadata-aware retrieval | 65.22 | 75.00 | 100 | 0 | 83.9 | 0.0181 |
| V4 | Regex tokenization | 63.04 | 70.00 | 100 | 0 | 82.9 | 0.0184 |
| V5 | Query cleaning | 100.00 | 98.33 | 100 | 0 | 82.6 | 0.0219 |
| V6 | Company coverage | 100.00 | 98.33 | 100 | 0 | 87.0 | 0.0219 |
| V7 | Metric-aware reranking | 100.00 | 98.33 | 100 | 0 | 81.3 | 0.0220 |
| V8 | Metadata-based abstention | 100.00 | 100.00 | 100 | 71.43 | 85.1 | 0.0182 |

The retained rate measures the proportion of answerable questions receiving non-empty retrieval results. The rejected rate measures the proportion of unanswerable questions receiving empty retrieval results.

Detailed question-level results and evaluation logs are available in `experiments/ablation/`. The aggregated results are stored in `experiments/ablation/summary.csv`.

### 5.3 Analysis of Individual Components

**V1: Structured table extraction.** Structured table extraction reduces recall by 2.17 percentage points and accuracy by 5.00 percentage points relative to B0. A possible explanation is that the new textual representation changes lexical frequencies and chunk boundaries without improving the naive retrieval strategy. Nevertheless, structured extraction preserves financial relationships required by the final system.

**V2: Improved chunking.** The revised chunking strategy recovers 2.17 percentage points in recall and 3.33 percentage points in accuracy. Preserving newline boundaries and using smaller chunks may improve evidence organization.

**V3: Metadata-aware retrieval.** Metadata filtering produces a substantial improvement, increasing recall from 28.26% to 65.22% and accuracy from 45.00% to 75.00%. This suggests that identifying the correct company, year, and document type is important for financial retrieval.

**V4: Regex tokenization.** Regex tokenization decreases recall to 63.04% and accuracy to 70.00%. More sophisticated tokenization does not necessarily improve lexical ranking in isolation. Its usefulness may depend on interactions with query cleaning and other components.

**V5: Query cleaning.** Query cleaning provides the largest incremental recall improvement, increasing Recall@5 by 36.96 percentage points and accuracy by 28.33 percentage points. Removing low-information terms allows BM25 to focus on relevant financial metrics.

**V6: Company coverage.** No additional aggregate improvement is observed because V5 already achieves complete recall on answerable public questions. The component is retained to encourage balanced evidence retrieval for comparison questions.

**V7: Metric-aware reranking.** The aggregate metrics remain unchanged. Although this component is designed to prioritize relevant financial rows, the experiment does not demonstrate an additional measurable benefit on the public dataset.

**V8: Metadata-based abstention.** The final variant rejects 10 out of 14 unanswerable questions while retaining all 46 answerable questions. Accuracy increases from 98.33% to 100%. The estimated API cost also decreases because fewer questions require generator calls.

### 5.4 Overall Findings

Compared with the naive baseline, the final system improves Recall@5 by 71.74 percentage points and answer accuracy by 53.33 percentage points.

Metadata-aware retrieval and query cleaning provide the largest observed improvements. The results also demonstrate that adding more sophisticated components does not always improve performance independently.

The final system requires 85.1 seconds and approximately USD 0.0182 for the recorded public evaluation. The additional runtime is largely associated with LLM-based query parsing.

## 6. Error Analysis

### 6.1 Missing Evidence in Comparison Questions

Question q003 asks which company had more employees at 31 December 2024: Northgate Payments or Northgate Robotics.

The naive baseline returns `NOT_FOUND`, whereas the expected answer is Northgate Robotics. The retrieval hit is false.

This failure illustrates the importance of retrieving complete evidence for multiple companies. The final system answers the question correctly.

### 6.2 Missing Financial Table Evidence

Question q012 asks for the long-term borrowing of Northgate Robotics at 31 December 2024.

The expected answer is 838.4 million USD, but B0 returns `NOT_FOUND` and fails the retrieval check.

Another example is q016, which asks for Corvane Pharma's gross profit in FY2024. V4 returns `NOT_FOUND` instead of the expected 1,805.4 million USD.

These cases demonstrate the difficulty of locating specific financial metrics using lexical retrieval alone. Both questions are answered correctly by the final implementation.

### 6.3 Unsupported Company and Incorrect Answer Generation

Question q001 asks for the cash and cash equivalents of Northgate Robotic Systems at 31 December 2025.

The expected answer is `NOT_FOUND`. However, V7 incorrectly generates the numerical answer 241.6.

The final abstention mechanism corrects this failure. This example highlights the risk of retrieving superficially similar financial documents when the requested entity is unsupported.

### 6.4 Remaining Abstention Limitations

Although V8 achieves 100% answer accuracy, four unanswerable questions still receive non-empty retrieval results:

| Question | Requested information | Retrieved source |
|---|---|---|
| q019 | Brightwater Energy's lobbying expenses | doc_032.html |
| q025 | Corvane Pharma's carbon offset purchases | doc_031.html |
| q033 | Northgate Robotics' largest-customer revenue | doc_038.html |
| q039 | Halcyon Freight's customer churn rate | doc_016.html |

These questions concern supported companies but request information that is not available in the retrieved evidence.

Metadata filtering alone cannot reliably distinguish between a supported document and a supported financial metric. The fixed generator correctly returns `NOT_FOUND` in all four cases, but retrieval-level abstention remains incomplete.

A possible future improvement is to incorporate more reliable metric-level evidence verification before returning retrieved chunks.

## 7. Limitations

First, the evaluation is conducted on a relatively small public dataset. The results may not generalize to unseen companies, document formats, or financial questions.

Second, LLM-based query parsing introduces additional latency and potential variability. The query parsing score differs slightly between some experimental runs.

Third, the cumulative ablation study measures components in a particular order. It does not independently establish the contribution of every component under all possible configurations.

Fourth, the baseline uses a configured recursive splitter rather than its default parameters. It also reuses the original document processing function for metadata extraction. These implementation choices should be considered when interpreting the baseline comparison.

Finally, the abstention mechanism is primarily metadata-based. It does not yet reliably detect missing financial metrics within otherwise relevant documents.

## 8. Reproducibility

The final retrieval implementation is contained in `hw4.py`.

The ablation script, `ablation.py`, constructs cumulative variants of the final implementation and runs each variant in a separate Python process using the original evaluation procedure.

The final ablation variant directly uses the submitted implementation without replacing its retrieval functions.

All reported experimental results are based on actual public evaluation runs. The API key and local virtual environment are excluded from version control.

## 9. Personal Reflection

The personal reflection for Task 6 will be provided separately in `REFLECTION.md`.
