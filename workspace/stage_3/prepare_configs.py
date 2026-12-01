from pathlib import Path
HERE = Path(__file__).resolve().parent
INV = "TypeOK CausalClosed ExactFacts UnreadExact ActiveZero PayloadSafety NoResurrection StrongConvergence OriginTargets AutoCausality ConversationIsolation ReminderCacheExact"
ALL = ("Admit", "Open", "Close", "Delete", "Clear", "Set", "Unset")

def tla_set(xs):
    return "{" + ", ".join(('"'+x+'"') if isinstance(x,str) else str(x) for x in xs) + "}"

def core(name, r=2, m=2, users=2, seed=0, seed_rem=False, kinds=ALL,
         incoming=(1,), first=(1,), partitions=False, detailed=False, fault="none",
         witness="none", live=False):
    text = "SPECIFICATION " + ("FairSpec" if live else "Spec") + "\nCONSTANTS\n"
    fields = {"R":tla_set(range(1,r+1)), "C":"{1, 2}", "M":tla_set(range(1,m+1)),
              "Incoming":tla_set(incoming), "FirstConv":tla_set(first),
              "MaxUser":str(users), "SeedCount":str(seed), "SeedReminder":str(seed_rem).upper(),
              "Kinds":tla_set(kinds), "Partitions":str(partitions).upper(),
              "DetailedNetwork":str(detailed).upper(), "Fault":'"'+fault+'"', "Witness":'"'+witness+'"'}
    text += "".join(f" {k} = {v}\n" for k,v in fields.items())
    text += "INVARIANTS\n " + INV + (" NoWitness" if witness!="none" else "") + "\n"
    if live: text += "PROPERTIES EventualIncorporation EventualConvergence\n"
    (HERE / (name+".cfg")).write_text(text, encoding="utf-8")

def main():
    core("core_2rep", detailed=True)
    core("core_3rep", r=3,m=4,incoming=(1,3),first=(1,2))
    core("core_partition",r=3,users=1,partitions=True,detailed=True)
    core("core_bulk",r=3,m=3,seed=2,users=2,kinds=("Admit","Clear"),incoming=(1,3),first=(1,2))
    core("core_late",r=3,m=3,seed=1,users=2,kinds=("Admit","Open","Clear"),incoming=(1,2),first=(1,2))
    core("core_admit3",r=3,m=3,users=3,kinds=("Admit",),incoming=(1,3),first=(1,2))
    core("core_reminder",r=3,m=0,users=3,kinds=("Set","Unset"),incoming=(),first=())
    core("core_reminder_reset",r=3,m=0,users=3,seed_rem=True,kinds=("Set","Unset"),incoming=(),first=())
    core("core_liveness",r=2,m=1,users=1,seed=1,kinds=("Open","Clear","Set"),incoming=(1,),first=(1,),partitions=True,detailed=True,live=True)
    for witness in ("switch","autoLocal","autoSync","duplicateAdmission","concurrentSettings","twoConversations","close","delete","clearReminder"):
        core("witness_"+witness,r=3,m=2,users=2,witness=witness)
    core("witness_bulk",r=3,m=2,users=1,seed=2,kinds=("Clear",),incoming=(1,),first=(1,2),witness="bulk")
    core("witness_offline",r=3,users=1,partitions=True,witness="offline")
    core("witness_reordering",r=3,users=2,kinds=("Admit",),witness="reordering")
    core("witness_duplicateDelivery",r=3,users=1,kinds=("Admit",),detailed=True,witness="duplicateDelivery")
    core("witness_lateClosed",r=3,m=2,users=3,kinds=("Open","Close","Admit"),witness="lateClosed")
    core("negative_no_auto",r=2,users=2,kinds=("Open","Admit"),fault="noAuto")
    core("negative_duplicate_count",r=2,users=2,kinds=("Admit",),fault="duplicateCount")
    core("negative_retarget",r=2,m=2,seed=1,users=2,kinds=("Admit","Clear"),incoming=(1,),first=(1,2),fault="retarget")
    core("negative_partial",r=2,m=2,seed=2,users=1,kinds=("Clear",),incoming=(1,),first=(1,2),fault="partial")
    core("negative_resurrection",r=2,m=1,seed=1,users=2,kinds=("Clear","Admit"),incoming=(1,),first=(1,),fault="resurrect")
    core("negative_reminder",r=3,m=0,users=3,kinds=("Set","Unset"),incoming=(),first=(),fault="clearConcurrent")
    core("negative_causal",r=3,m=2,users=2,kinds=("Admit",),fault="noCausal")
    print("Prepared core, witness, and negative-control configurations.")

if __name__ == "__main__": main()
