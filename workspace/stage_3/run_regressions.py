import pathlib, subprocess, sys
root=pathlib.Path(__file__).resolve().parent
prefix=sys.argv[1] if len(sys.argv)>1 else 'repro_'
for name in ('Auto','Reminder','Duplicate','Clear','Witness','Resurrect','ResetAll','NoAuto'):
    args=[sys.executable,str(root/'run_tlc.py'),prefix+name.lower(), '--config',name+'.cfg','--seconds','60']
    if name!='NoAuto': args+=['--module','Regressions']
    subprocess.run(args,cwd=root,check=True)
