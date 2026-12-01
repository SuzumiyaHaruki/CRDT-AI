from pathlib import Path
root=Path(__file__).resolve().parent
def cfg(name,n,m,b,fault='None',track=False,spec='SafetySpec',extra='',case=None):
    text=f'SPECIFICATION {spec}\nCONSTANTS\n NR = {n}\n NM = {m}\n Budget = {b}\n Fault = "{fault}"\n Track = {str(track).upper()}\n'
    if case: text+=f' Case = "{case}"\n'
    text+='INVARIANT Safety\n'+extra+'\nCHECK_DEADLOCK FALSE\n'
    (root/name).write_text(text,encoding='utf-8')
cfg('ThreeReplica.cfg',3,3,2)
cfg('Simulation.cfg',3,3,8,track=True)
cfg('NoAuto.cfg',2,1,2,fault='NoAuto')
for case in ('Auto','Reminder','Duplicate','Clear'):
    cfg(case+'.cfg',3,4,12,track=True,spec='RSpec',extra='INVARIANT Expected\nPROPERTY Finished',case=case)
cfg('Witness.cfg',3,4,12,track=True,spec='RSpec',extra='INVARIANT NoWitness',case='Auto')
cfg('Resurrect.cfg',3,4,12,fault='Resurrect',spec='RSpec',case='Duplicate')
cfg('ResetAll.cfg',3,4,12,fault='ResetAll',spec='RSpec',case='Reminder')
