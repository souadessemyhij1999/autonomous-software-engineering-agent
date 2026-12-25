"""Requirements -> implementation -> isolated test execution -> failure feedback -> retry -> report."""
import argparse
import json
import time
from pathlib import Path
from .models import MockBackend, OllamaBackend
from .runner import run_tests

ROOT=Path(__file__).resolve().parents[1]

def perform(task_id, backend, max_attempts=3):
    task=ROOT / 'benchmark' / 'tasks' / task_id
    spec=(task/'requirements.md').read_text(encoding='utf-8')
    prompt=(f'Implement solution.py for the requirement below. Do not write tests.\n\n{spec}\n')
    start=time.monotonic()
    history=[]
    for i in range(max_attempts):
        code=backend.generate(task_id,prompt,i)
        passed, output=run_tests(task,code)
        history.append({'attempt':i+1,'passed':passed,'feedback':output[:1500]})
        if passed: break
        prompt += ('\nPrevious implementation:\n'+code+'\nTest failures:\n'+output[-3000:]+
                   '\nFix the implementation; leave the acceptance tests unchanged.\n')
    result={'task':task_id,'success':bool(history[-1]['passed']),'attempts':len(history),
            'elapsed_seconds':round(time.monotonic()-start,2),'history':history}
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--backend',choices=['mock','ollama'],default='mock')
    p.add_argument('--model',default='qwen2.5-coder:7b')
    p.add_argument('--attempts',type=int,default=3)
    a=p.parse_args()
    if a.attempts<1 or a.attempts>10: p.error('attempts must be between 1 and 10')
    backend=MockBackend() if a.backend=='mock' else OllamaBackend(a.model)
    results=[perform(t.name,backend,max_attempts=a.attempts) for t in sorted((ROOT/'benchmark'/'tasks').iterdir()) if t.is_dir()]
    report=ROOT/'reports'/'results.json'
    report.parent.mkdir(exist_ok=True)
    report.write_text(json.dumps(results,indent=2),encoding='utf-8')
    print(json.dumps({'tasks':len(results),'pass_rate':sum(x['success'] for x in results)/len(results),
                      'mean_attempts':sum(x['attempts'] for x in results)/len(results), 'results':results},indent=2))
    print('Saved report:',report)

if __name__=='__main__':main()
