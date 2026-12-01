from prepare_configs import core,HERE
core("core_both_conversations",r=3,m=4,users=2,seed=4,incoming=(1,3),first=(1,2),kinds=("Open","Close","Delete","Clear","Set","Unset"))
core("sequential",r=2,m=2,users=4)
path=HERE/"sequential.cfg"
path.write_text(path.read_text(encoding="utf-8").replace("SPECIFICATION Spec","SPECIFICATION SerialSpec")+"INVARIANT NoConcurrency\n",encoding="utf-8")
goals={
 "threeOrigins":dict(r=3,m=3,users=3,kinds=("Admit",),incoming=(1,3),first=(1,2)),
 "ackDelete":dict(r=3,m=1,users=2,seed=1,kinds=("Open","Delete")),
 "duplicateDelete":dict(r=3,m=1,users=2,seed=1,kinds=("Admit","Delete")),
 "cleanup":dict(r=3,m=1,users=2,kinds=("Admit","Clear")),
 "afterReconnect":dict(r=3,m=1,users=1,kinds=("Admit",),partitions=True,detailed=True),
 "crossCausalBuffer":dict(r=3,m=2,users=2,kinds=("Admit",)),
}
for goal,options in goals.items():
    name="coverage_"+goal
    core(name,**options)
    path=HERE/(name+".cfg")
    text=path.read_text(encoding="utf-8").replace("CONSTANTS\n",f'CONSTANTS\n Goal = "{goal}"\n')
    path.write_text(text+"INVARIANT NoGoal\n",encoding="utf-8")
print("Prepared larger retained histories, sequential check, and interaction witnesses.")
