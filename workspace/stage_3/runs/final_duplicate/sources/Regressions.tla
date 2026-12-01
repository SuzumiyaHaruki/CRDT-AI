-------------------------- MODULE Regressions --------------------------
EXTENDS ChatHistory
CONSTANT Case
VARIABLE pc
allvars == <<vars,pc>>
AutoPlan == <<
 <<"local",1,"admit",1,1>>, <<"local",1,"open",1,0>>,
 <<"local",1,"admit",1,2>>, <<"local",1,"open",2,0>>,
 <<"local",1,"admit",2,3>>, <<"toggle",3>>, <<"toggle",3>>,
 <<"deliver",2,1>>, <<"fetch",2,1>>, <<"apply",2,1>>,
 <<"local",2,"set",2,0>>, <<"deliver",3,7>>,
 <<"local",3,"open",1,0>>, <<"fetch",3,1>>,
 <<"deliver",3,1>>, <<"apply",3,1>>, <<"replay",3,1>> >>
ReminderPlan == <<
 <<"local",1,"set",1,0>>, <<"local",2,"set",1,0>>,
 <<"local",1,"reset",1,0>>, <<"deliver",3,1>>,
 <<"apply",3,1>>, <<"deliver",3,3>>,
 <<"deliver",3,2>>, <<"apply",3,2>>,
 <<"apply",3,3>>, <<"local",3,"reset",1,0>> >>
DuplicatePlan == <<
 <<"local",1,"admit",1,1>>, <<"local",2,"admit",1,1>>,
 <<"local",1,"delete",1,1>>, <<"deliver",1,2>>, <<"apply",1,2>>,
 <<"local",1,"admit",1,1>>, <<"replay",1,2>> >>
ClearPlan == <<
 <<"local",1,"admit",1,1>>, <<"local",1,"admit",1,2>>,
 <<"local",2,"admit",1,4>>, <<"local",1,"set",1,0>>,
 <<"local",1,"clear",1,0>>, <<"deliver",1,3>>, <<"fetch",1,4>>,
 <<"apply",1,3>>, <<"local",1,"open",1,0>>, <<"local",1,"close",1,0>>,
 <<"local",1,"admit",2,3>>, <<"local",1,"open",2,0>> >>
Plan == CASE Case="Auto" -> AutoPlan [] Case="Reminder" -> ReminderPlan
         [] Case="Duplicate" -> DuplicatePlan [] Case="Clear" -> ClearPlan
Invoke(r,k,c,m) ==
 /\ (k # "set" \/ ~Rem(state[r],c))
 /\ (k # "reset" \/ Rem(state[r],c))
 /\ (k # "close" \/ active[r]=c)
 /\ (k # "delete" \/ m \in Vis(state[r],c))
 /\ Local(r,k,c,CASE k="admit" \/ k="delete" -> {m}
                  [] k="open" -> Inc(Vis(state[r],c))
                  [] k="clear" -> Vis(state[r],c) [] OTHER -> {})
Step == /\ pc <= Len(Plan)
        /\ LET p == Plan[pc] IN
           CASE p[1]="local" -> Invoke(p[2],p[3],p[4],p[5])
             [] p[1]="deliver" -> Deliver(p[2],p[3])
             [] p[1]="apply" -> Incorporate(p[2],p[3])
             [] p[1]="fetch" -> Fetch(p[2],p[3])
             [] p[1]="toggle" -> Toggle(p[2])
             [] p[1]="replay" -> Replay(p[2],p[3])
        /\ pc'=pc+1
RInit == Init /\ pc=1
RSpec == RInit /\ [][Step]_allvars /\ WF_allvars(Step)
Finished == <> (pc=Len(Plan)+1)
Expected ==
 /\ (Case="Auto" /\ pc=Len(Plan)+1 => ~NoWitness)
 /\ (Case="Reminder" /\ pc=10 => Rem(state[3],1))
 /\ (Case="Reminder" /\ pc=Len(Plan)+1 => ~Rem(state[3],1))
 /\ (Case="Duplicate" /\ pc=Len(Plan)+1 => state[1].v={} /\ state[1].d={1})
 /\ (Case="Clear" /\ pc=Len(Plan)+1 =>
       state[1].v={3,4} /\ Rem(state[1],1) /\ state[1].n[1]=0 /\ state[1].n[2]=0)
=============================================================================
