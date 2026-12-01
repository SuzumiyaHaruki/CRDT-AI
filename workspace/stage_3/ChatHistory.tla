---------------------------- MODULE ChatHistory ----------------------------
EXTENDS Naturals, Integers, Sequences, FiniteSets, TLC

CONSTANTS R, C, M, Incoming, FirstConv, MaxUser, SeedCount, SeedReminder,
          Kinds, Partitions, DetailedNetwork, Fault, Witness

VARIABLES st, log, users, flight, inbox, online, stable, netWitness, frameOK
vars == <<st, log, users, flight, inbox, online, stable, netWitness, frameOK>>

Conv(m) == IF m \in FirstConv THEN 1 ELSE 2
Key(m) == 100 - 10*m
Seeds == 1..SeedCount
SeedLen == SeedCount + IF SeedReminder THEN 1 ELSE 0
Limit == SeedLen + MaxUser + Cardinality(R)*Cardinality(M) + 1
PotentialDots == R \X (1..Limit)
Zero == [i \in R |-> 0]
ZeroCC == [c \in C |-> Zero]
VLE(a,b) == \A i \in R : a[i] <= b[i]
VMax(a,b) == [i \in R |-> IF a[i] > b[i] THEN a[i] ELSE b[i]]
Vis(s,c) == {m \in s.a \ s.d : Conv(m)=c}
IV(s,c) == Vis(s,c) \cap Incoming
UnreadSet(s,c) == IV(s,c) \ s.h
Rem(s,c) == s.live[c] > 0
RECURSIVE Sorted(_)
Sorted(S) == IF S={} THEN <<>> ELSE
  LET m == CHOOSE x \in S : \A y \in S : Key(x) <= Key(y)
  IN <<m>> \o Sorted(S \ {m})
Obs(s,c) == <<Sorted(Vis(s,c)),s.unread[c],Rem(s,c)>>
Frame(a,b,c) == \A q \in C \ {c} : Obs(a,q)=Obs(b,q)
Dots == UNION {{<<o,n>> : n \in 1..Len(log[o])} : o \in R}
E(d) == log[d[1]][d[2]]
Seen(r) == {d \in Dots : d[2] <= st[r].v[d[1]]}
InPast(d,e) == d[2] <= e.ctx[d[1]]
OA(r) == {E(d).m : d \in {x \in Seen(r) : E(x).kind="Admit"}}
OH(r) == UNION {E(d).target : d \in {x \in Seen(r) : E(x).kind \in {"Open","Auto"}}}
OD(r) == UNION {E(d).target : d \in {x \in Seen(r) : E(x).kind \in {"Delete","Clear"}}}
ORem(r,c) == \E d \in Seen(r) :
  /\ E(d).kind="Set" /\ E(d).c=c
  /\ ~\E q \in Seen(r) : E(q).kind="Unset" /\ E(q).c=c /\ InPast(d,E(q))

Make(s,r,k,c,m,via,trigger,off) ==
  [o |-> r, n |-> s.v[r]+1, ctx |-> s.v, kind |-> k, c |-> c, m |-> m,
   target |-> CASE k="Open" -> IV(s,c)
               [] k="Clear" -> Vis(s,c)
               [] k \in {"Delete","Auto"} -> {m}
               [] OTHER -> {},
   basis |-> Vis(s,c), ibasis |-> IV(s,c), activeBefore |-> s.act,
   via |-> via, trigger |-> trigger, offline |-> off]

SeedEvent(n) ==
  [o |-> 1, n |-> n, ctx |-> [i \in R |-> IF i=1 THEN n-1 ELSE 0],
   kind |-> IF n<=SeedCount THEN "Admit" ELSE "Set",
   c |-> IF n<=SeedCount THEN Conv(n) ELSE 1,
   m |-> IF n<=SeedCount THEN n ELSE 0,
   target |-> {}, basis |-> {}, ibasis |-> {}, activeBefore |-> 0,
   via |-> "seed", trigger |-> <<0,0>>, offline |-> FALSE]
InitState ==
  [v |-> [i \in R |-> IF i=1 THEN SeedLen ELSE 0], a |-> Seeds,
   h |-> {}, d |-> {}, p |-> Seeds, safe |-> {}, act |-> 0,
   sm |-> [c \in C |-> [i \in R |-> IF SeedReminder /\ c=1 /\ i=1 THEN SeedLen ELSE 0]],
   cm |-> ZeroCC, live |-> [c \in C |-> IF SeedReminder /\ c=1 THEN 1 ELSE 0],
   unread |-> [c \in C |-> Cardinality({m \in Seeds \cap Incoming : Conv(m)=c})]]
Init ==
  /\ st = [r \in R |-> InitState]
  /\ log = [r \in R |-> IF r=1 THEN [n \in 1..SeedLen |-> SeedEvent(n)] ELSE <<>>]
  /\ users=0 /\ flight={} /\ inbox=[r \in R |-> {}]
  /\ online=R /\ stable=~Partitions /\ netWitness=FALSE /\ frameOK=TRUE

Target(s,e,remote) ==
  LET raw == IF Fault="retarget" /\ remote /\ e.kind="Clear" THEN Vis(s,e.c)
             ELSE IF Fault="retarget" /\ remote /\ e.kind="Open" THEN IV(s,e.c)
             ELSE e.target
  IN IF Fault="partial" /\ remote /\ e.kind="Clear" /\ Cardinality(raw)>1
     THEN {CHOOSE m \in raw : TRUE} ELSE raw

Apply(s,e,remote) ==
  LET t == Target(s,e,remote)
      add == e.kind="Admit"
      ack == e.kind \in {"Open","Auto"}
      del == e.kind \in {"Clear","Delete"}
      a2 == IF add THEN s.a \cup {e.m} ELSE s.a
      d2 == IF del THEN s.d \cup t ELSE
            IF Fault="resurrect" /\ add THEN s.d \ {e.m} ELSE s.d
      h2 == IF ack THEN s.h \cup t ELSE s.h
      p2 == IF add /\ e.m \notin s.safe THEN s.p \cup {e.m} ELSE s.p
      deltaAdd == IF add THEN
        IF e.m \in Incoming /\ e.m \notin s.d /\ e.m \notin s.h /\
           (e.m \notin s.a \/ Fault="duplicateCount") THEN 1 ELSE 0
        ELSE 0
      deltaSub == IF ack \/ del THEN Cardinality(UnreadSet(s,e.c) \cap t) ELSE 0
      cancel == IF Fault="clearConcurrent" /\ remote THEN s.v ELSE e.ctx
      sm2 == IF e.kind="Set" THEN
         [s.sm EXCEPT ![e.c][e.o]=IF @>e.n THEN @ ELSE e.n] ELSE s.sm
      cm2 == IF e.kind="Unset" THEN [s.cm EXCEPT ![e.c]=VMax(@,cancel)] ELSE s.cm
      before == Cardinality({i \in R : s.sm[e.c][i]>s.cm[e.c][i]})
      after == Cardinality({i \in R : sm2[e.c][i]>cm2[e.c][i]})
      deltaLive == IF Fault="badReminderCache" /\ e.kind="Unset" THEN 0 ELSE after-before
  IN [s EXCEPT !.v[e.o]=e.n, !.a=a2, !.d=d2, !.h=h2, !.p=p2,
       !.sm=sm2, !.cm=cm2, !.live[e.c]=@+deltaLive,
       !.unread[e.c]=@+deltaAdd-deltaSub]

AutoNeeded(before,after,e) == IF e.kind#"Admit" THEN FALSE ELSE
  /\ e.m \notin (before.a \ before.d)
  /\ e.m \in (after.a \ after.d) \cap Incoming
  /\ after.act=e.c /\ e.m \notin after.h /\ Fault#"noAuto"

Guard(s,k,c,m) ==
  /\ IF k \in {"Admit","Delete"} THEN m \in M /\ Conv(m)=c ELSE m=0
  /\ CASE k="Admit" -> TRUE
       [] k="Open" -> TRUE
       [] k="Close" -> s.act=c
       [] k="Delete" -> m \in Vis(s,c)
       [] k="Clear" -> TRUE
       [] k="Set" -> ~Rem(s,c)
       [] k="Unset" -> Rem(s,c)
       [] OTHER -> FALSE

Local(r,k,c,m) ==
  /\ users < MaxUser /\ Guard(st[r],k,c,m)
  /\ LET old == st[r]
         control == [old EXCEPT !.act=IF k="Open" THEN c ELSE IF k="Close" THEN 0 ELSE @]
         e == Make(old,r,k,c,m,"user",<<0,0>>,r \notin online)
         base == Apply(control,e,FALSE)
         auto == AutoNeeded(old,base,e)
         ae == Make(base,r,"Auto",c,m,"external",<<e.o,e.n>>,r \notin online)
         result == IF auto THEN Apply(base,ae,FALSE) ELSE base
     IN /\ st'=[st EXCEPT ![r]=result]
        /\ log'=[log EXCEPT ![r]=IF auto THEN Append(Append(@,e),ae) ELSE Append(@,e)]
        /\ frameOK'=(frameOK /\ Frame(old,result,c))
  /\ users'=users+1
  /\ UNCHANGED <<flight,inbox,online,stable,netWitness>>

Ready(r,d) ==
  /\ d \in inbox[r] /\ d[2]=st[r].v[d[1]]+1
  /\ (VLE(E(d).ctx,st[r].v) \/ Fault="noCausal")
Incorporate(r,d) ==
  /\ d \in Dots /\ Ready(r,d)
  /\ LET e == E(d)
         old == st[r]
         base == Apply(old,e,TRUE)
         auto == AutoNeeded(old,base,e)
         ae == Make(base,r,"Auto",e.c,e.m,"sync",d,r \notin online)
         result == IF auto THEN Apply(base,ae,FALSE) ELSE base
     IN /\ st'=[st EXCEPT ![r]=result]
        /\ log'=IF auto THEN [log EXCEPT ![r]=Append(@,ae)] ELSE log
        /\ frameOK'=(frameOK /\ Frame(old,result,e.c))
        /\ netWitness'=(netWitness \/ (Witness="lateClosed" /\ e.kind="Admit" /\
              old.act=0 /\ e.m \notin old.a /\
              \E q \in Seen(r) : E(q).o=r /\ E(q).kind="Close" /\ E(q).c=e.c))
  /\ inbox'=[inbox EXCEPT ![r]=@ \ {d}]
  /\ UNCHANGED <<users,flight,online,stable>>

Send(r,d) ==
  /\ DetailedNetwork /\ d \in Dots /\ r#d[1] /\ r \in online /\ d[1] \in online
  /\ d[2]>st[r].v[d[1]] /\ <<r,d>> \notin flight
  /\ flight'=flight \cup {<<r,d>>}
  /\ UNCHANGED <<st,log,users,inbox,online,stable,netWitness,frameOK>>
Deliver(r,d) ==
  /\ IF DetailedNetwork THEN <<r,d>> \in flight ELSE
       d \in Dots /\ r#d[1] /\ d[2]>st[r].v[d[1]]
  /\ r \in online /\ d[1] \in online
  /\ flight'=flight \ {<<r,d>>}
  /\ inbox'=[inbox EXCEPT ![r]=@ \cup {d}]
  /\ netWitness'=(netWitness \/
       (Witness="duplicateDelivery" /\ (d \in inbox[r] \/ d[2]<=st[r].v[d[1]])) \/
       (Witness="reordering" /\ (~VLE(E(d).ctx,st[r].v) \/ d[2]>st[r].v[d[1]]+1)))
  /\ UNCHANGED <<st,log,users,online,stable,frameOK>>
Drop(r,d) ==
  /\ <<r,d>> \in flight /\ flight'=flight \ {<<r,d>>}
  /\ UNCHANGED <<st,log,users,inbox,online,stable,netWitness,frameOK>>
Replay(r,d) ==
  /\ d \in inbox[r] /\ d[2]<=st[r].v[d[1]]
  /\ inbox'=[inbox EXCEPT ![r]=@ \ {d}]
  /\ UNCHANGED <<st,log,users,flight,online,stable,netWitness,frameOK>>
Partition(S) ==
  /\ Partitions /\ ~stable /\ S \subseteq R /\ S#online /\ online'=S
  /\ UNCHANGED <<st,log,users,flight,inbox,stable,netWitness,frameOK>>
Heal ==
  /\ ~stable /\ stable'=TRUE /\ online'=R
  /\ UNCHANGED <<st,log,users,flight,inbox,netWitness,frameOK>>
Reclaim(r,m) ==
  /\ m \in st[r].p /\ m \in st[r].d /\ \A q \in R : m \in st[q].a
  /\ st'=[st EXCEPT ![r].p=@ \ {m}, ![r].safe=@ \cup {m}]
  /\ UNCHANGED <<log,users,flight,inbox,online,stable,netWitness,frameOK>>

Next ==
  \/ \E r \in R,k \in Kinds,c \in C,m \in M \cup {0} : Local(r,k,c,m)
  \/ \E r \in R,d \in Dots : Send(r,d) \/ Deliver(r,d) \/ Drop(r,d) \/ Replay(r,d) \/ Incorporate(r,d)
  \/ \E S \in SUBSET R : Partition(S)
  \/ Heal
  \/ \E r \in R,m \in M : Reclaim(r,m)
Spec == Init /\ [][Next]_vars
FairSpec == Spec /\ WF_vars(Heal) /\
  (\A r \in R,d \in PotentialDots :
     /\ WF_vars(Send(r,d)) /\ SF_vars(Deliver(r,d))
     /\ WF_vars(Incorporate(r,d)) /\ WF_vars(Replay(r,d)))

TypeOK ==
  /\ users \in 0..MaxUser /\ online \subseteq R /\ stable \in BOOLEAN
  /\ flight \subseteq (R \X PotentialDots)
  /\ \A r \in R :
       /\ st[r].v \in [R -> 0..Limit] /\ st[r].act \in C \cup {0}
       /\ st[r].a \subseteq M /\ st[r].h \subseteq Incoming /\ st[r].d \subseteq M
       /\ st[r].p \subseteq M /\ st[r].safe \subseteq st[r].d
       /\ inbox[r] \subseteq Dots
       /\ st[r].sm \in [C -> [R -> 0..Limit]] /\ st[r].cm \in [C -> [R -> 0..Limit]]
       /\ st[r].live \in [C -> 0..Cardinality(R)]
       /\ st[r].unread \in [C -> 0..Cardinality(M)]
CausalClosed == \A r \in R :
  /\ st[r].v[r]=Len(log[r])
  /\ \A o \in R : st[r].v[o]<=Len(log[o])
  /\ \A d \in Seen(r) : VLE(E(d).ctx,st[r].v)
ExactFacts == \A r \in R :
  /\ st[r].a=OA(r) /\ st[r].h=OH(r) /\ st[r].d=OD(r)
  /\ \A c \in C : Rem(st[r],c)=ORem(r,c)
UnreadExact == \A r \in R,c \in C : st[r].unread[c]=Cardinality(UnreadSet(st[r],c))
ActiveZero == \A r \in R : st[r].act#0 => st[r].unread[st[r].act]=0
PayloadSafety == \A r \in R : (st[r].a \ st[r].d) \subseteq st[r].p
NoResurrection == \A r \in R : (st[r].a \ st[r].d) \cap OD(r)={}
StrongConvergence == \A r,q \in R : st[r].v=st[q].v =>
  \A c \in C : Obs(st[r],c)=Obs(st[q],c)
OriginTargets == \A d \in Dots :
  /\ (E(d).kind="Open" => E(d).target=E(d).ibasis)
  /\ (E(d).kind="Clear" => E(d).target=E(d).basis)
  /\ (E(d).kind \in {"Delete","Auto"} => E(d).target={E(d).m})
AutoCausality == \A d \in Dots : E(d).kind="Auto" =>
  /\ E(d).trigger \in Dots /\ InPast(E(d).trigger,E(d))
  /\ E(d).activeBefore=E(d).c /\ E(d).m \in Incoming
ConversationIsolation == frameOK
ReminderCacheExact == \A r \in R,c \in C : st[r].live[c]=Cardinality({i \in R : st[r].sm[c][i]>st[r].cm[c][i]})
EventualIncorporation == \A d \in PotentialDots : (d \in Dots) ~> (\A r \in R : d \in Seen(r))
EventualConvergence == <>[](\A r,q \in R,c \in C : Obs(st[r],c)=Obs(st[q],c))

WitnessFound == netWitness \/
  CASE Witness="switch" -> \E d \in Dots : E(d).kind="Open" /\ E(d).activeBefore#0 /\ E(d).activeBefore#E(d).c
    [] Witness="autoLocal" -> \E d \in Dots : E(d).kind="Auto" /\ E(d).via="external"
    [] Witness="autoSync" -> \E d \in Dots : E(d).kind="Auto" /\ E(d).via="sync"
    [] Witness="bulk" -> \E d \in Dots : E(d).kind="Clear" /\ Cardinality(E(d).target)>1
    [] Witness="duplicateAdmission" -> \E d,q \in Dots : d#q /\ E(d).kind="Admit" /\ E(q).kind="Admit" /\ E(d).m=E(q).m
    [] Witness="concurrentSettings" -> \E d,q \in Dots : d#q /\ E(d).kind="Set" /\ E(q).kind="Set" /\ E(d).c=E(q).c /\ ~InPast(d,E(q)) /\ ~InPast(q,E(d))
    [] Witness="offline" -> \E d \in Dots : E(d).offline
    [] Witness="twoConversations" -> \E d,q \in Dots : E(d).c#E(q).c
    [] Witness="close" -> \E d \in Dots : E(d).kind="Close"
    [] Witness="delete" -> \E d \in Dots : E(d).kind="Delete"
    [] Witness="clearReminder" -> \E d \in Dots : E(d).kind="Unset"
    [] OTHER -> FALSE
NoWitness == ~WitnessFound
=============================================================================
