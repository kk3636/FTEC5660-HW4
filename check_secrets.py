"""Local pre-push safety check. Reports paths only, never key values."""
import re
import subprocess
import sys
from pathlib import Path
from dotenv import dotenv_values

def git(*args, input=None, accepted=(0,)):
    p = subprocess.run(['git', *args], input=input, text=True, capture_output=True)
    if p.returncode not in accepted:
        raise RuntimeError(f'git {args[0]} failed (exit {p.returncode})')
    return p.stdout

root = Path(git('rev-parse','--show-toplevel').strip())
key = dotenv_values(root / '.env').get('DEEPSEEK_API_KEY')
if not key:
    sys.exit('STOP: Local .env has no DEEPSEEK_API_KEY. Cannot check the exact key.')

def unwanted(path):
    parts = Path(path).parts
    return any(x in ('.venv', '__pycache__') for x in parts) or any(x == '.env' or (x.startswith('.env.') and x not in ('.env.example','.env.sample','.env.template')) for x in parts) or Path(path).suffix in ('.pkl','.pickle','.pyc') or Path(path).name == '.DS_Store'

tracked = git('ls-files','-z').split('\0')
history = git('log','--all','--format=','--name-only','-z').split('\0')
issues = set()
for path in tracked + history:
    path = path.strip('\n')
    if path and unwanted(path): issues.add('Sensitive/generated path: '+path)
commits = git('rev-list','--all').splitlines()
# Fixed-string matching uses stdin, not a command-line argument or printed output.
for commit in commits:
    for path in git('grep','-I','-l','-F','-f','-',commit,'--',input=key+'\n',accepted=(0,1)).splitlines():
        issues.add('Exact current API key found: '+path)
    for path in git('grep','-I','-l','-E',r'sk-[A-Za-z0-9_-]{20,}',commit,'--',accepted=(0,1)).splitlines():
        issues.add('Possible API key found: '+path)
for path in git('grep','--cached','-I','-l','-F','-f','-','--',input=key+'\n',accepted=(0,1)).splitlines():
    issues.add('Exact current API key in staging index: '+path)
if issues:
    print('STOP: review these paths before pushing. Do not share key contents.')
    for issue in sorted(issues): print(issue)
    sys.exit(1)
print(f'PASS: checked {len(commits)} reachable commits, tracked paths and staging index; no matching key or prohibited path detected.')
print('This is a targeted check, not a guarantee that every possible secret is absent.')
