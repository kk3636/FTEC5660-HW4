"""Run cumulative ablations with the original hw4 runner in separate processes."""
import argparse
import csv
import inspect
import re
import subprocess
import sys
from pathlib import Path

NAMES = ['B0_naive', 'V1_tables', 'V2_chunking', 'V3_metadata', 'V4_tokenizer', 'V5_query_cleaning', 'V6_company_coverage', 'V7_metric_ranking', 'V8_abstention']
ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'experiments' / 'ablation'


def configure(h, stage):
    from bs4 import BeautifulSoup
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    original_chunk = h.chunk_document
    original_retrieve = h.retrieve
    if stage < 2:
        # Extract the identical metadata without running the table converter.
        # The prefix ends before the original document-content transformation.
        metadata_source = inspect.getsource(original_chunk)
        metadata_source = metadata_source.split('    # 5. Convert tables into readable text', 1)[0]
        metadata_source = metadata_source.replace('def chunk_document(', 'def extract_metadata(', 1)
        metadata_source += '    return metadata\n'
        namespace = dict(h.__dict__)
        exec(compile(metadata_source, '<ablation metadata>', 'exec'), namespace)
        extract_metadata = namespace['extract_metadata']
        splitter = RecursiveCharacterTextSplitter()
        # The official runner otherwise discards chunks >1500 characters.
        # Relax the cap only for these two experimental worker processes.
        # Their Task 1.2 scores are not official submission scores.
        h.MAX_CHUNK_CHARS = max(h.MAX_CHUNK_CHARS, splitter._chunk_size)
        def chunk(file_name, html):
            meta = extract_metadata(file_name, html)
            soup = BeautifulSoup(html, 'html.parser')
            if stage == 1:
                for table in soup.find_all('table'):
                    replacement = soup.new_tag('div')
                    replacement.string = h.table_to_text(str(table))
                    table.replace_with(replacement)
            text = soup.get_text()
            return [h.Document(page_content=t, metadata=meta.copy()) for t in splitter.split_text(text)]
        h.chunk_document = chunk
    if stage < 4:
        h.tokenize = lambda text: text.lower().split()
    if stage < 3:
        h.parse_query = lambda question: {'companies': [], 'fiscal_year': None, 'doc_type': None}
        def retrieve(index, question):
            scores = index['bm25'].get_scores(h.tokenize(question))
            order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
            return [index['chunks'][i] for i in order[:h.MAX_RETRIEVED]]
        h.retrieve = retrieve
        return
    if stage == 8:
        return  # exact submitted implementation
    # Derive variants from the submitted function, keeping unchanged blocks identical.
    src = inspect.getsource(original_retrieve)
    def replace_block(start, end, replacement):
        nonlocal src
        a, b = src.index(start), src.index(end)
        src = src[:a] + replacement + src[b:]
    replace_block('    # 2. Reject unknown companies', '    # 3. Remove company names', '''    matched_companies = target_companies & known_companies
    if doc_type == "research_report":
        target_companies = matched_companies

''')
    replace_block('    # 6. Reject unsupported', '    # 7. Financial metric', '''    if not candidates:
        candidates = list(range(len(chunks)))

''')
    if stage < 5:
        replace_block('    # 3. Remove company names', '    # 5. Filter candidates', '    query_tokens = tokenize(question)\n    scores = bm25.get_scores(query_tokens)\n\n')
    if stage < 7:
        replace_block('    # 7. Financial metric', '    # 8. Rank candidates', '    final_scores = {i: float(scores[i]) for i in candidates}\n\n')
    if stage < 6:
        replace_block('    # 9. Ensure company coverage', '    # 10. Fill remaining', '    selected = []\n\n')
    else:
        src = src.replace('        if not target_companies.issubset(covered):\n            return []\n', '')
    exec(compile(src, '<ablation retrieve>', 'exec'), h.__dict__)


def summarize():
    rows = []
    for name in NAMES:
        path = OUT / (name + '.csv')
        if not path.exists():
            continue
        with path.open() as f:
            data = list(csv.DictReader(f))
        a = [r for r in data if r['category'] != 'unanswerable']
        u = [r for r in data if r['category'] == 'unanswerable']
        log = (OUT / (name + '.txt')).read_text()
        def pct(n, d): return round(100*n/d, 2)
        costs = re.findall(r"'cost_usd': ([0-9.eE+-]+)", '\n'.join(line for line in log.splitlines() if line.startswith(('Your usage:', 'Generator usage:'))))
        seconds = re.search(r'^Time: ([\d.]+)s', log, re.M)
        rows.append(dict(version=name, recall_pct=pct(sum(r['retrieval_hit']=='True' for r in a),len(a)), accuracy_pct=pct(sum(r['correct']=='True' for r in data),len(data)), kept_pct=pct(sum(bool(r['retrieved']) for r in a),len(a)), rejected_pct=pct(sum(not r['retrieved'] for r in u),len(u)), seconds=seconds.group(1) if seconds else '', cost_usd=round(sum(map(float,costs)),6) if costs else ''))
    if rows:
        with (OUT/'summary.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
        print((OUT/'summary.csv').read_text())


def main():
    p=argparse.ArgumentParser(); p.add_argument('--stage',type=int,choices=range(9)); p.add_argument('--worker',action='store_true'); p.add_argument('--summary',action='store_true'); args=p.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    if args.summary:
        summarize(); return
    if args.worker:
        import hw4 as h
        configure(h,args.stage)
        sys.argv=['hw4.py','--data-folder',str(ROOT/'public_test'),'--output',str(OUT/(NAMES[args.stage]+'.csv'))]
        h.main(); return
    for stage in ([args.stage] if args.stage is not None else range(9)):
        name=NAMES[stage]; print('\n=== '+name+' ===',flush=True)
        with (OUT/(name+'.txt')).open('w') as log:
            proc=subprocess.Popen([sys.executable,'-u',str(Path(__file__).resolve()),'--worker','--stage',str(stage)],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            for line in proc.stdout:
                print(line,end='',flush=True); log.write(line); log.flush()
            if proc.wait(): raise SystemExit('Failed: '+name)
    summarize()

if __name__=='__main__': main()
