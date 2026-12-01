------------------------- MODULE VerificationCoverage -----------------------
EXTENDS ChatHistory
CONSTANT Goal
GoalReached ==
  CASE Goal="threeOrigins" ->
    /\ \A r \in R : \E d \in Dots : E(d).o=r /\ E(d).kind="Admit"
    /\ Cardinality({E(d).m : d \in Dots})>=2
    /\ \A d,q \in Dots : E(d).o#E(q).o => ~InPast(d,E(q))
  [] Goal="ackDelete" ->
    \E d,q \in Dots :
      /\ E(d).kind="Open" /\ E(q).kind="Delete"
      /\ E(d).target \cap E(q).target # {}
      /\ ~InPast(d,E(q)) /\ ~InPast(q,E(d))
      /\ \E r \in R : d \in Seen(r) /\ q \in Seen(r)
  [] Goal="duplicateDelete" ->
    \E d,q \in Dots :
      /\ E(d).kind="Admit" /\ E(q).kind="Delete" /\ E(d).m \in E(q).target
      /\ ~InPast(d,E(q)) /\ ~InPast(q,E(d))
      /\ \E r \in R : d \in Seen(r) /\ q \in Seen(r)
  [] Goal="cleanup" -> \E r \in R : st[r].safe#{}
  [] Goal="afterReconnect" ->
    /\ stable /\ \E d \in Dots : E(d).offline
    /\ \A r \in R : Seen(r)=Dots
  [] Goal="crossCausalBuffer" ->
    \E r \in R : \E d \in inbox[r] :
      /\ d[2]=st[r].v[d[1]]+1
      /\ \E o \in R \ {d[1],r} :
          /\ E(d).ctx[o]>st[r].v[o]
          /\ log[o][E(d).ctx[o]].c#E(d).c
NoGoal == ~GoalReached
=============================================================================
