import argparse, datetime, hashlib, json, pathlib, re, subprocess, time
ROOT=pathlib.Path(__file__).resolve().parent
JAVA=r'C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.exe'
JAR=r'C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar'
p=argparse.ArgumentParser(); p.add_argument('name'); p.add_argument('--config',default='TargetCache.cfg')
p.add_argument('--seconds',type=int,default=60); a=p.parse_args()
out=ROOT/'runs'/a.name; out.mkdir(parents=True,exist_ok=False); (out/'sources').mkdir()
files=[ROOT/'TargetCache.tla',ROOT/a.config,ROOT/'run_cache_tlc.py',
       ROOT/'../stage_2/algorithm_specification.md',ROOT/'../stage_2/pseudocode.md']
hashes={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
for f in files: (out/'sources'/f.name).write_bytes(f.read_bytes())
cmd=[JAVA,'-Xmx1024m','-XX:+UseParallelGC','-cp',JAR,'tlc2.TLC','-workers','1',
     '-coverage','1','-metadir',str(out/'states'),'-config',a.config,'TargetCache']
started=datetime.datetime.now(datetime.timezone.utc).isoformat(); start=time.monotonic(); status='completed'
with (out/'output.log').open('w',encoding='utf-8') as stream:
    proc=subprocess.Popen(cmd,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    try: code=proc.wait(timeout=a.seconds)
    except subprocess.TimeoutExpired: status='time_budget'; proc.kill(); code=proc.wait()
meta=dict(command=cmd,cwd=str(ROOT),started_utc=started,time_budget_seconds=a.seconds,heap_mib=1024,
          elapsed_seconds=round(time.monotonic()-start,3),status=status,exit_code=code,hashes=hashes)
(out/'run.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
print(json.dumps({k:meta[k] for k in ('status','exit_code','elapsed_seconds')}))
for line in (out/'output.log').read_text(encoding='utf-8').splitlines():
    if re.search(r'Error:|No error|states generated|distinct states|Finished',line): print(line)
