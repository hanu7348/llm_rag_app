"""Inspect evidence-grounded output on the known synthetic quality fixture."""
import argparse
import json
import sys
from pathlib import Path
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / 'backend' / '.env')
(ROOT / '.runtime').mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT/'backend'))
from app.config import settings
from app import ai
parser=argparse.ArgumentParser()
parser.add_argument('--model',default='qwen2.5:7b')
parser.add_argument('--question',default='')
args=parser.parse_args()
settings().llm_model=args.model
baseline=json.loads((ROOT/'backend'/'tests'/'fixtures'/'quality-cases.json').read_text(encoding='utf8'))
results=[]
for row in baseline['cases']:
    if args.question and row['question']['number'] != args.question:
        continue
    original_generate=ai.generate
    def capture(*positional,**kwargs):
        output=original_generate(*positional,**kwargs)
        (ROOT/'.runtime'/'latest-evidence-raw.json').write_text(json.dumps(output,indent=2),encoding='utf8')
        return output
    ai.generate=capture
    try:
        result=ai.analyze_answer(row['question'],row['answer'],row['sources'])
    finally:
        ai.generate=original_generate
    results.append({'question':row['question']['number'],'feedback':result})
    print(json.dumps(results[-1],ensure_ascii=True),flush=True)
(ROOT/'.runtime'/f"evidence-check-{args.model.replace(':','-')}.json").write_text(json.dumps(results,indent=2),encoding='utf8')
