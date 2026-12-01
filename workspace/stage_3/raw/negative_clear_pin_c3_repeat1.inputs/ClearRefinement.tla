-------------------------- MODULE ClearRefinement --------------------------
EXTENDS Naturals, Integers, FiniteSets, TLC
CONSTANTS Fault, Witness, MaxSteps
VARIABLES ref, impl, step, target, pins, cleared, frameOK, continued
vars == <<ref,impl,step,target,pins,cleared,frameOK,continued>>
M == {1,2,3}
C == {1,2}
Incoming == {1,3}
Conv(m) == IF m \in {1,2} THEN 1 ELSE 2
InConv(c) == {m \in M : Conv(m)=c}
V(s,c) == (s.a \ s.d) \cap InConv(c)
U(s,c) == (V(s,c) \cap Incoming) \ s.h
Build(a,d,h,safe,active,rem) ==
  [a |-> a, d |-> d, h |-> h, safe |-> safe, p |-> a \ (d \cap safe),
   vis |-> [c \in C |-> (a \ d) \cap InConv(c)],
   inc |-> [c \in C |-> (a \ d) \cap InConv(c) \cap Incoming],
   hist |-> [c \in C |-> (a \ d) \cap InConv(c)],
   unread |-> [c \in C |-> Cardinality(((a \ d) \cap InConv(c) \cap Incoming) \ h)],
   act |-> active, rem |-> rem, seq |-> 0]
Well(s) ==
  /\ s.d \subseteq s.a /\ s.h \subseteq s.a \cap Incoming /\ s.safe \subseteq s.a
  /\ \A c \in C : /\ s.vis[c]=V(s,c) /\ s.inc[c]=V(s,c) \cap Incoming
                   /\ s.hist[c]=V(s,c) /\ s.unread[c]=Cardinality(U(s,c))
  /\ s.a \ s.d \subseteq s.p /\ s.p \subseteq s.a
  /\ s.act \in C => s.unread[s.act]=0
Init ==
  /\ \E a \in SUBSET M :
      \E d \in SUBSET a, h \in SUBSET (a \cap Incoming),
         safe \in SUBSET a, active \in C \cup {0}, rem \in [C -> BOOLEAN] :
       LET s == Build(a,d,h,safe,active,rem)
       IN /\ Well(s) /\ ref=s /\ impl=s
  /\ step=0 /\ target={} /\ pins={} /\ cleared=FALSE /\ frameOK=TRUE /\ continued=FALSE

OneDelete(s,m,c) ==
  LET fresh == m \notin s.d
      sub == IF fresh /\ m \in Incoming \ s.h THEN 1 ELSE 0
  IN [s EXCEPT !.d=@ \cup {m},
       !.p=IF m \in s.safe THEN @ \ {m} ELSE @,
       !.vis[c]=@ \ {m}, !.inc[c]=@ \ {m}, !.hist[c]=@ \ {m},
       !.unread[c]=@-sub]
RECURSIVE EraseEach(_,_,_)
EraseEach(s,t,c) == IF t={} THEN s ELSE
  LET m == CHOOSE x \in t : \A y \in t : x<=y
  IN EraseEach(OneDelete(s,m,c),t \ {m},c)
Bulk(s,t,c) ==
  [s EXCEPT !.d=IF Fault="skipFacts" THEN @ ELSE @ \cup t,
       !.p=@ \ (t \cap s.safe), !.vis[c]={}, !.inc[c]={}, !.hist[c]={}, !.unread[c]=0]
Bump(s) == [s EXCEPT !.seq=@+1]
Other(s,c) == <<s.vis[3-c],s.inc[3-c],s.hist[3-c],s.unread[3-c],s.rem[3-c]>>
LocalClear(c) ==
  /\ step=0 /\ c \in C
  /\ LET t == ref.vis[c]
         a == Bump(EraseEach(ref,t,c))
         b == Bump(Bulk(impl,t,c))
     IN /\ t=impl.vis[c] /\ ref'=a /\ impl'=b /\ target'=t
        /\ pins'=IF Fault="dropPin" THEN {} ELSE t
        /\ frameOK'=(Other(impl,c)=Other(b,c))
  /\ step'=step+1 /\ cleared'=TRUE /\ UNCHANGED continued
RemoteDelete(c,t) ==
  /\ step<MaxSteps /\ c \in C /\ t \subseteq ref.a \cap InConv(c)
  /\ ref'=Bump(EraseEach(ref,t,c))
  /\ impl'=Bump(IF Fault="resetRemote" THEN Bulk(impl,t,c) ELSE EraseEach(impl,t,c))
  /\ step'=step+1 /\ UNCHANGED <<target,pins,cleared,frameOK,continued>>
Admit(s,m) ==
  LET c == Conv(m)
      new == m \notin s.a
      auto == new /\ m \in Incoming /\ s.act=c
      visible == m \notin s.d
      delta == IF new /\ m \in Incoming /\ ~auto THEN 1 ELSE 0
  IN [s EXCEPT !.a=@ \cup {m}, !.h=IF auto THEN @ \cup {m} ELSE @,
       !.p=IF m \in s.d \cap s.safe THEN @ ELSE @ \cup {m},
       !.vis[c]=IF visible THEN @ \cup {m} ELSE @,
       !.hist[c]=IF visible THEN @ \cup {m} ELSE @,
       !.inc[c]=IF visible /\ m \in Incoming THEN @ \cup {m} ELSE @,
       !.unread[c]=@+delta, !.seq=@+1]
Continue(m) ==
  /\ step>0 /\ step<MaxSteps /\ m \in M
  /\ ref'=Admit(ref,m) /\ impl'=Admit(impl,m)
  /\ continued'=(continued \/ (cleared /\ m \notin ref.a))
  /\ step'=step+1 /\ UNCHANGED <<target,pins,cleared,frameOK>>
Next == (\E c \in C : LocalClear(c)) \/
        (\E c \in C, t \in SUBSET M : RemoteDelete(c,t)) \/
        (\E m \in M : Continue(m))
Spec == Init /\ [][Next]_vars
TypeOK == /\ step \in 0..MaxSteps /\ target \subseteq M /\ pins \subseteq M
          /\ ref.a \subseteq M /\ impl.a \subseteq M
SameState == ref=impl
DerivedIndexes == Well(impl)
TargetOwnership == cleared => target \subseteq pins
Isolation == frameOK
NoWitness == ~(Witness="bulkLate" /\ cleared /\ Cardinality(target)=2 /\ continued)
=============================================================================
