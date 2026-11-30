"""Refresh Task 5 README sections from actual ablation results; no API calls."""
import csv
import re
from pathlib import Path

root = Path(__file__).resolve().parent
out = root / 'experiments' / 'ablation'
readme = root / 'README.md'
names = ['B0_naive', 'V1_tables', 'V2_chunking', 'V3_metadata', 'V4_tokenizer', 'V5_query_cleaning', 'V6_company_coverage', 'V7_metric_ranking', 'V8_abstention']
labels = ['Naive RAG', 'Structured table extraction', 'Improved chunking', 'Metadata-aware retrieval', 'Regex tokenization', 'Query cleaning', 'Company coverage', 'Metric-aware reranking', 'Metadata-based abstention']

def load(path):
    with path.open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))

rows = load(out / 'summary.csv')
assert [r['version'] for r in rows] == names, 'Missing or out-of-order ablation results'
question_rows = [load(out / (n + '.csv')) for n in names]
assert all(len(q) == 60 for q in question_rows), 'Expected 60 questions per variant'
for i in (0, 1):
    assert (out / (names[i] + '.txt')).exists()
    assert not any('Generator failed on' in line or 'Traceback (most recent call last)' in line for line in (out / (names[i] + '.txt')).read_text().splitlines()), 'Failed run; rerun the affected stage before updating README'

def v(i, key): return float(rows[i][key])
def delta(i, key): return v(i, key) - v(i - 1, key)
def version(i): return 'B0' if i == 0 else f'V{i}'
def esc(s): return str(s).replace('|', r'\|').replace('\n', ' ')

lines = ['''## 5. Ablation Study

### 5.1 Experimental Setup

All variants use the same 40 public documents and 60 questions (46 answerable, 14 unanswerable), the same fixed generator, and the same question-level evaluation criteria. Each variant cumulatively changes one pipeline component.

B0 extracts raw text with BeautifulSoup `get_text()`, attaches the required metadata extracted from the document itself, splits text with `RecursiveCharacterTextSplitter()` using its defaults, and retrieves global BM25 Top-5 with lowercase whitespace tokens. It uses neither query parsing nor retrieval abstention. V1 changes only the table representation; V2 switches to the submitted document processing and chunking component.

The provided runner normally excludes chunks longer than 1,500 characters. To implement the required default-splitter baseline without discarding its longer chunks, the ablation worker relaxes the length cap only for B0 and V1. This does not modify `hw4.py`, the generator, or the final implementation. Task 1.2 scores from these two experimental configurations are not official submission scores. The independent Task 1.1 test calls the submitted table converter, but B0 does not use that converter for retrieval content or metadata. Before V8, an empty metadata candidate set falls back to global retrieval.

B0 and V1 were rerun after correcting their splitter settings; V2–V8 retain their recorded results because their configurations were unchanged. These are single-run observations, and LLM variability may affect comparisons.

### 5.2 Experimental Results

| Version | Component introduced | Recall@5 (%) | Accuracy (%) | Retained (%) | Rejected (%) | Time (s) | Cost (USD) |
|---|---|---:|---:|---:|---:|---:|---:|''']
for i, r in enumerate(rows):
    lines.append(f"| {version(i)} | {labels[i]} | {v(i,'recall_pct'):.2f} | {v(i,'accuracy_pct'):.2f} | {v(i,'kept_pct'):.2f} | {v(i,'rejected_pct'):.2f} | {v(i,'seconds'):.1f} | {v(i,'cost_usd'):.4f} |")
lines.append('''
Retained means answerable questions receiving non-empty retrieval; rejected means unanswerable questions receiving empty retrieval. Costs combine the query-processing and generator cost estimates. All values are from `experiments/ablation/summary.csv`; question-level CSVs and logs are in the same directory.

### 5.3 Analysis of Individual Components
''')
explanations = [
    'Structured rows preserve labels and values, but changing the textual representation can also change chunk boundaries and term frequencies. This may help or hurt naive lexical retrieval.',
    'The submitted chunking component removes irrelevant HTML, preserves newline boundaries, and uses a shorter overlapping window. These changes can improve evidence organization, although shorter chunks can also separate related information.',
    'Query parsing and metadata filtering constrain the company, fiscal year and document type, reducing competition from similar financial documents.',
    'Regex normalization handles fiscal years, numbers and punctuation; it changes lexical matching and may interact with later query cleaning.',
    'Removing company names and low-information tokens lets BM25 focus on the requested financial metric after metadata constraints are identified.',
    'Selecting evidence for each requested company is intended to improve comparisons. With recall already at its ceiling, no additional public-set gain is demonstrated.',
    'Metric-aware reranking favors row-label matches and financial values. Unchanged aggregate metrics do not establish an independent public-set benefit.',
    'The final abstention mechanism rejects unsupported entities or metadata combinations and checks required company coverage; fewer non-empty contexts can reduce generator usage.'
]
for i, explanation in enumerate(explanations, 1):
    lines.append(f"**{version(i)}: {labels[i]}.** Recall changes by {delta(i,'recall_pct'):+.2f} percentage points and accuracy by {delta(i,'accuracy_pct'):+.2f} percentage points compared with {version(i-1)}. {explanation}\n")
lines.append(f'''### 5.4 Overall Findings

Relative to corrected B0, V8 changes Recall@5 by {v(8,'recall_pct')-v(0,'recall_pct'):+.2f} percentage points and answer accuracy by {v(8,'accuracy_pct')-v(0,'accuracy_pct'):+.2f} percentage points. In the recorded run, the final system achieves {v(8,'recall_pct'):.2f}% recall and {v(8,'accuracy_pct'):.2f}% accuracy, with {v(8,'kept_pct'):.2f}% answerable retention and {v(8,'rejected_pct'):.2f}% unanswerable rejection. The final run takes {v(8,'seconds'):.1f} seconds and costs approximately USD {v(8,'cost_usd'):.4f}. These public results do not guarantee private-set performance.

## 6. Error Analysis

### 6.1 Question-level failures

The examples below are selected from actual incorrect answers in the recorded CSVs. A false retrieval hit means the required evidence was not fully retrieved; it does not establish the precise reason for the ranking failure.

| Variant / ID | Category | Question | Returned answer | Expected answer | Retrieval hit |
|---|---|---|---|---|---|''')
for i in (0, 1, 4, 7):
    errors = [q for q in question_rows[i] if q['correct'] == 'False']
    selected = []
    for category in ('comparison', 'table', 'fact', 'unanswerable'):
        found = next((q for q in errors if q['category'] == category), None)
        if found: selected.append(found)
    for q in selected[:2]:
        lines.append('| ' + ' | '.join(map(esc, [version(i)+' / '+q['id'], q['category'], q['question'], q['answer'], q['expected'], q['retrieval_hit'] or 'N/A'])) + ' |')
lines.append('''
For comparison questions, evidence from both companies is required; a chunk from only one company is insufficient. Financial table questions require the correct row and year, not merely a related document. These requirements explain why retrieval failures can produce `NOT_FOUND` even for answerable questions.

The recorded V7 error on q001 gives a numerical answer (241.6) to an unsupported company question, where the expected answer is `NOT_FOUND`. V8 answers this question correctly, illustrating the value of abstention rather than relying exclusively on lexical similarity.

### 6.2 Remaining abstention limitations

The final version still retrieves chunks for the following unanswerable questions:

| ID | Question | Retrieved source(s) | Generator answer |
|---|---|---|---|''')
for q in question_rows[8]:
    if q['category']=='unanswerable' and q['retrieved']:
        lines.append('| ' + ' | '.join(map(esc, [q['id'],q['question'],q['retrieved'],q['answer']])) + ' |')
lines.append('''
Metadata filtering cannot reliably distinguish a supported company/document from a supported metric. More reliable metric-level evidence verification could improve retrieval abstention without rejecting answerable questions. This remains a limitation even when the generator itself correctly refuses to answer.
''')
old = readme.read_text(encoding='utf-8')
assert '## 5. Ablation Study' in old and '## 7. Limitations' in old, 'README headings differ; edit manually instead'
new = old[:old.index('## 5. Ablation Study')] + '\n'.join(lines).rstrip() + '\n\n' + old[old.index('## 7. Limitations'):]
new = re.sub(r'Fourth, the baseline uses a configured recursive splitter[^\n]*', 'Fourth, B0 and V1 use the default recursive splitter and an experimental length cap adjustment so the runner retains their longer chunks. The final submission still enforces the original 1,500-character limit.', new)
new = re.sub(r'The personal reflection for Task 6 will be provided separately in `REFLECTION\.md`\.', 'See [Task 6 Personal Reflection (English and Chinese)](REFLECTION.md).', new)
if '(REFLECTION.md)' not in new:
    new += '\n\n[Task 6 Personal Reflection (English and Chinese)](REFLECTION.md)\n'
readme.write_text(new, encoding='utf-8')
print('Updated README.md from the actual ablation CSVs.')
