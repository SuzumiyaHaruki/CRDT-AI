---------------------------- MODULE CoreLiveness ----------------------------
EXTENDS ChatHistory
InitialSeq(o) == IF o=1 THEN SeedLen ELSE 0
FuturePerOrigin == MaxUser + IF "Admit" \in Kinds THEN Cardinality(Incoming) ELSE 0
FutureDots == UNION {{<<o,n>> : n \in (InitialSeq(o)+1)..(InitialSeq(o)+FuturePerOrigin)} : o \in R}
FutureDotBound == \A d \in Dots : d[2]<=InitialSeq(d[1])+FuturePerOrigin
CompiledFairSpec == Spec /\ WF_vars(Heal) /\
  (\A o \in R : \A r \in R \ {o} : \A n \in (InitialSeq(o)+1)..(InitialSeq(o)+FuturePerOrigin) :
     LET d == <<o,n>> IN
       /\ WF_vars(Send(r,d)) /\ SF_vars(Deliver(r,d))
       /\ WF_vars(Incorporate(r,d)) /\ WF_vars(Replay(r,d)))
=============================================================================
