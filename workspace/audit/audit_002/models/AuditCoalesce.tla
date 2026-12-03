--------------------------- MODULE AuditCoalesce ---------------------------
EXTENDS Naturals, FiniteSets, Sequences, TLC
CONSTANTS R, F, MaxOps, Fault
Zero == [r \in R |-> 0]
Cover(a,b) == \A r \in R : a[r]>=b[r]
Join(a,b) == [r \in R |-> IF a[r]>=b[r] THEN a[r] ELSE b[r]]
VARIABLES events, v, facts, journal, plan, pulse
vars == <<events,v,facts,journal,plan,pulse>>
Ids == 1..Len(events)
Expected(w) == UNION {events[i].full : i \in {j \in Ids : events[j].n<=w[events[j].o]}}
Eligible(i) == i \in plan.todo /\ Cover(plan.work,i.base)
                                   /\ ~Cover(plan.work,i.ending)
CanExtend == \E i \in plan.todo : Eligible(i)
Init ==
 /\ events = <<>> /\ v=[r \in R |-> Zero] /\ facts=[r \in R |-> {}]
 /\ journal=[r \in R |-> {}] /\ pulse=FALSE
 /\ plan=[on |-> FALSE, src |-> CHOOSE r \in R:TRUE, dst |-> CHOOSE r \in R:TRUE,
      base |-> Zero, work |-> Zero, goal |-> Zero, source |-> {}, fields |-> {}, todo |-> {}]
Make(r,t) ==
 LET e == [o |-> r,n |-> v[r][r]+1,base |-> v[r],
           ending |-> [v[r] EXCEPT ![r]=@+1], full |-> t, delta |-> t\facts[r]]
 IN /\ Len(events)<MaxOps /\ t \subseteq F
    /\ events'=Append(events,e)
    /\ v'=[v EXCEPT ![r]=e.ending] /\ facts'=[facts EXCEPT ![r]=@\cup t]
    /\ journal'=[journal EXCEPT ![r]=@\cup{[base |-> e.base, ending |-> e.ending, delta |-> e.delta]}]
    /\ UNCHANGED <<plan,pulse>>
Entry(s,d,i,p) ==
 /\ i \in journal[s]
 /\ (Fault="NoGuard" \/ Cover(v[d],i.base))
 /\ IF Fault="Partial" THEN Cardinality(i.delta)>=2
             /\ p \subseteq i.delta /\ p # {} /\ p # i.delta
       ELSE p=i.delta
 /\ v'=[v EXCEPT ![d]=Join(@,i.ending)]
 /\ facts'=[facts EXCEPT ![d]=@\cup p]
 /\ journal'=[journal EXCEPT ![d]=@\cup{i}]
 /\ UNCHANGED <<events,plan,pulse>>
Checkpoint(s,d) ==
 /\ s#d /\ v'=[v EXCEPT ![d]=Join(@,v[s])]
 /\ facts'=[facts EXCEPT ![d]=@\cup facts[s]]
 /\ UNCHANGED <<events,journal,plan,pulse>>
Discard(r) ==
 /\ journal[r]#{} /\ journal'=[journal EXCEPT ![r]={}]
 /\ UNCHANGED <<events,v,facts,plan,pulse>>
Begin(s,d) ==
 /\ ~plan.on /\ s#d
 /\ plan'=[on |-> TRUE,src |-> s,dst |-> d,base |-> v[d],work |-> v[d],
       goal |-> v[s],source |-> facts[s],fields |-> {},todo |-> journal[s]]
 /\ UNCHANGED <<events,v,facts,journal,pulse>>
Extend ==
 /\ plan.on
 /\ \E i \in plan.todo : /\ Eligible(i)
       /\ plan'=[plan EXCEPT !.work=Join(@,i.ending),
                           !.fields=@\cup i.delta, !.todo=@\{i}]
 /\ UNCHANGED <<events,v,facts,journal,pulse>>
Finish ==
 LET useDelta == Cover(plan.work,plan.goal)
     end == IF useDelta THEN plan.work ELSE plan.goal
     data == IF useDelta THEN plan.fields ELSE plan.source
 IN /\ plan.on /\ (useDelta \/ ~CanExtend)
    /\ v'=[v EXCEPT ![plan.dst]=Join(@,end)]
    /\ facts'=[facts EXCEPT ![plan.dst]=@\cup data]
    /\ plan'=[plan EXCEPT !.on=FALSE]
    /\ UNCHANGED <<events,journal,pulse>>
Noise == /\ pulse'=~pulse /\ UNCHANGED <<events,v,facts,journal,plan>>

Coalesce(r,p,q) ==
 /\ p \in journal[r] /\ q \in journal[r] /\ p # q
 /\ p.ending = q.base
 /\ (Fault="CoalesceNonempty" \/ (p.delta={} /\ q.delta={}))
 /\ journal'=[journal EXCEPT ![r]=(@\{p,q})\cup
                  {[base |-> p.base,ending |-> q.ending,delta |-> {}]}]
 /\ UNCHANGED <<events,v,facts,plan,pulse>>

Next == \/ \E r \in R,t \in SUBSET F : Make(r,t)
        \/ \E s,d \in R : \E i \in journal[s],p \in SUBSET F : Entry(s,d,i,p)
        \/ \E s,d \in R : Checkpoint(s,d) \/ Begin(s,d)
        \/ \E r \in R : Discard(r)
        \/ Extend \/ Finish \/ Noise
        \/ \E r \in R : \E p,q \in journal[r] : Coalesce(r,p,q)
Spec == Init /\ [][Next]_vars
FairSpec == Spec /\ WF_vars(Extend) /\ WF_vars(Finish)
CompletePrefixes == \A r \in R :
 /\ facts[r]=Expected(v[r])
 /\ \A i \in Ids : events[i].n<=v[r][events[i].o] => Cover(v[r],events[i].base)
PlanCertificate == plan.on =>
 /\ Cover(v[plan.dst],plan.base)
 /\ Expected(plan.base) \cup plan.fields = Expected(plan.work)
 /\ plan.source=Expected(plan.goal)
Safety == CompletePrefixes /\ PlanCertificate
Terminates == plan.on ~> ~plan.on
=============================================================================
