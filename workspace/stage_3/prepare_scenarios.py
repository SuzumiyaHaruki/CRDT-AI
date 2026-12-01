from pathlib import Path
from prepare_configs import core, HERE
for name,case,m,users,seed,rem,inc,first in [
    ("scenario_open7","open7",7,3,5,False,tuple(range(1,8)),tuple(range(1,8))),
    ("scenario_close7","close7",7,4,5,False,tuple(range(1,8)),tuple(range(1,8))),
    ("scenario_clear","clearConcurrent",3,3,2,False,(1,3),(1,2,3)),
    ("scenario_reminder","reminderReset",0,4,0,True,(),())]:
    core(name,r=3,m=m,users=users,seed=seed,seed_rem=rem,incoming=inc,first=first)
    path=HERE/(name+".cfg")
    text=path.read_text(encoding="utf-8").replace("SPECIFICATION Spec", "SPECIFICATION CaseSpec")
    text=text.replace("CONSTANTS\n",f'CONSTANTS\n Case = "{case}"\n')
    text += "INVARIANT ScenarioSafety\nPROPERTY ScenarioProgress\n"
    path.write_text(text,encoding="utf-8")
print("Prepared example regressions with nondeterministic communication.")
