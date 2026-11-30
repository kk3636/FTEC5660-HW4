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

All variants use the same 40 public documents and 60 questions (46 answerable, 14 unanswerable), the same fixed generator, and the same question-level evaluation criteria. Each variant cumulatively changes one pipeline component.

B0 extracts raw text with BeautifulSoup `get_text()`, attaches the required metadata extracted from the document itself, splits text with `RecursiveCharacterTextSplitter()` using its defaults, and retrieves global BM25 Top-5 with lowercase whitespace tokens. It uses neither query parsing nor retrieval abstention. V1 changes only the table representation; V2 switches to the submitted document processing and chunking component.

The provided runner normally excludes chunks longer than 1,500 characters. To implement the required default-splitter baseline without discarding its longer chunks, the ablation worker relaxes the length cap only for B0 and V1. This does not modify `hw4.py`, the generator, or the final implementation. Task 1.2 scores from these two experimental configurations are not official submission scores. The independent Task 1.1 test calls the submitted table converter, but B0 does not use that converter for retrieval content or metadata. Before V8, an empty metadata candidate set falls back to global retrieval.

B0 and V1 were rerun after correcting their splitter settings; V2–V8 retain their recorded results because their configurations were unchanged. These are single-run observations, and LLM variability may affect comparisons.

### 5.2 Experimental Results

| Version | Component introduced | Recall@5 (%) | Accuracy (%) | Retained (%) | Rejected (%) | Time (s) | Cost (USD) |
|---|---|---:|---:|---:|---:|---:|---:|
| B0 | Naive RAG | 28.26 | 60.00 | 100.00 | 0.00 | 12.6 | 0.0342 |
| V1 | Structured table extraction | 39.13 | 50.00 | 100.00 | 0.00 | 12.9 | 0.0414 |
| V2 | Improved chunking | 28.26 | 45.00 | 100.00 | 0.00 | 11.3 | 0.0179 |
| V3 | Metadata-aware retrieval | 65.22 | 75.00 | 100.00 | 0.00 | 83.9 | 0.0181 |
| V4 | Regex tokenization | 63.04 | 70.00 | 100.00 | 0.00 | 82.9 | 0.0184 |
| V5 | Query cleaning | 100.00 | 98.33 | 100.00 | 0.00 | 82.6 | 0.0219 |
| V6 | Company coverage | 100.00 | 98.33 | 100.00 | 0.00 | 87.0 | 0.0219 |
| V7 | Metric-aware reranking | 100.00 | 98.33 | 100.00 | 0.00 | 81.3 | 0.0220 |
| V8 | Metadata-based abstention | 100.00 | 100.00 | 100.00 | 71.43 | 85.1 | 0.0182 |

Retained means answerable questions receiving non-empty retrieval; rejected means unanswerable questions receiving empty retrieval. Costs combine the query-processing and generator cost estimates. All values are from `experiments/ablation/summary.csv`; question-level CSVs and logs are in the same directory.

### 5.3 Analysis of Individual Components

**V1: Structured table extraction.** Recall changes by +10.87 percentage points and accuracy by -10.00 percentage points compared with B0. Structured rows preserve labels and values, but changing the textual representation can also change chunk boundaries and term frequencies. This may help or hurt naive lexical retrieval.

**V2: Improved chunking.** Recall changes by -10.87 percentage points and accuracy by -5.00 percentage points compared with V1. The submitted chunking component removes irrelevant HTML, preserves newline boundaries, and uses a shorter overlapping window. These changes can improve evidence organization, although shorter chunks can also separate related information.

**V3: Metadata-aware retrieval.** Recall changes by +36.96 percentage points and accuracy by +30.00 percentage points compared with V2. Query parsing and metadata filtering constrain the company, fiscal year and document type, reducing competition from similar financial documents.

**V4: Regex tokenization.** Recall changes by -2.18 percentage points and accuracy by -5.00 percentage points compared with V3. Regex normalization handles fiscal years, numbers and punctuation; it changes lexical matching and may interact with later query cleaning.

**V5: Query cleaning.** Recall changes by +36.96 percentage points and accuracy by +28.33 percentage points compared with V4. Removing company names and low-information tokens lets BM25 focus on the requested financial metric after metadata constraints are identified.

**V6: Company coverage.** Recall changes by +0.00 percentage points and accuracy by +0.00 percentage points compared with V5. Selecting evidence for each requested company is intended to improve comparisons. With recall already at its ceiling, no additional public-set gain is demonstrated.

**V7: Metric-aware reranking.** Recall changes by +0.00 percentage points and accuracy by +0.00 percentage points compared with V6. Metric-aware reranking favors row-label matches and financial values. Unchanged aggregate metrics do not establish an independent public-set benefit.

**V8: Metadata-based abstention.** Recall changes by +0.00 percentage points and accuracy by +1.67 percentage points compared with V7. The final abstention mechanism rejects unsupported entities or metadata combinations and checks required company coverage; fewer non-empty contexts can reduce generator usage.

### 5.4 Overall Findings

Relative to corrected B0, V8 changes Recall@5 by +71.74 percentage points and answer accuracy by +40.00 percentage points. In the recorded run, the final system achieves 100.00% recall and 100.00% accuracy, with 100.00% answerable retention and 71.43% unanswerable rejection. The final run takes 85.1 seconds and costs approximately USD 0.0182. These public results do not guarantee private-set performance.

## 6. Error Analysis

### 6.1 Question-level failures

The examples below are selected from actual incorrect answers in the recorded CSVs. A false retrieval hit means the required evidence was not fully retrieved; it does not establish the precise reason for the ranking failure.

| Variant / ID | Category | Question | Returned answer | Expected answer | Retrieval hit |
|---|---|---|---|---|---|
| B0 / q003 | comparison | Which company had more employees at 31 December 2024: Northgate Payments or Northgate Robotics? | NOT_FOUND | Northgate Robotics | False |
| B0 / q016 | table | What was Corvane Pharma's gross profit in FY2024, in USD millions? | NOT_FOUND | 1805.4 | False |
| V1 / q003 | comparison | Which company had more employees at 31 December 2024: Northgate Payments or Northgate Robotics? | NOT_FOUND | Northgate Robotics | False |
| V1 / q012 | table | How much long-term borrowing did Northgate Robotics report at 31 December 2024, in USD millions? | NOT_FOUND | 838.4 | False |
| V4 / q004 | comparison | Which company had the higher net income in FY2024: Kestrel Semiconductor or Halcyon Freight? | NOT_FOUND | Kestrel Semiconductor | False |
| V4 / q016 | table | What was Corvane Pharma's gross profit in FY2024, in USD millions? | NOT_FOUND | 1805.4 | False |
| V7 / q001 | unanswerable | How much cash and cash equivalents did Northgate Robotic Systems hold at 31 December 2025, in USD millions? | 241.6 | NOT_FOUND | N/A |

For comparison questions, evidence from both companies is required; a chunk from only one company is insufficient. Financial table questions require the correct row and year, not merely a related document. These requirements explain why retrieval failures can produce `NOT_FOUND` even for answerable questions.

The recorded V7 error on q001 gives a numerical answer (241.6) to an unsupported company question, where the expected answer is `NOT_FOUND`. V8 answers this question correctly, illustrating the value of abstention rather than relying exclusively on lexical similarity.

### 6.2 Remaining abstention limitations

The final version still retrieves chunks for the following unanswerable questions:

| ID | Question | Retrieved source(s) | Generator answer |
|---|---|---|---|
| q019 | What were Brightwater Energy's lobbying expenses in FY2025, in USD millions? | doc_032.html | NOT_FOUND |
| q025 | How much did Corvane Pharma spend on carbon offset purchases in FY2025, in USD millions? | doc_031.html | NOT_FOUND |
| q033 | How much revenue did Northgate Robotics earn from its largest single customer in FY2025, in USD millions? | doc_038.html | NOT_FOUND |
| q039 | What was Halcyon Freight's customer churn rate in FY2025, in percent? | doc_016.html | NOT_FOUND |

Metadata filtering cannot reliably distinguish a supported company/document from a supported metric. More reliable metric-level evidence verification could improve retrieval abstention without rejecting answerable questions. This remains a limitation even when the generator itself correctly refuses to answer.

## 7. Limitations

First, the evaluation is conducted on a relatively small public dataset. The results may not generalize to unseen companies, document formats, or financial questions.

Second, LLM-based query parsing introduces additional latency and potential variability. The query parsing score differs slightly between some experimental runs.

Third, the cumulative ablation study measures components in a particular order. It does not independently establish the contribution of every component under all possible configurations.

Fourth, B0 and V1 use the default recursive splitter and an experimental length cap adjustment so the runner retains their longer chunks. The final submission still enforces the original 1,500-character limit.

Finally, the abstention mechanism is primarily metadata-based. It does not yet reliably detect missing financial metrics within otherwise relevant documents.

## 8. Reproducibility

The final retrieval implementation is contained in `hw4.py`.

The ablation script, `ablation.py`, constructs cumulative variants of the final implementation and runs each variant in a separate Python process using the original evaluation procedure.

The final ablation variant directly uses the submitted implementation without replacing its retrieval functions.

All reported experimental results are based on actual public evaluation runs. The API key and local virtual environment are excluded from version control.

## 9. Personal Reflection

See [Task 6 Personal Reflection (English and Chinese)](REFLECTION.md).
