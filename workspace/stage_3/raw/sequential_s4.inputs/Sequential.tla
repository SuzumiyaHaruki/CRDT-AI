----------------------------- MODULE Sequential -----------------------------
EXTENDS ChatHistory
AllSeen == \A r \in R : Seen(r)=Dots
SerialUser == AllSeen /\ (\E k \in Kinds,c \in C,m \in M \cup {0} : Local(1,k,c,m))
SerialNext == SerialUser \/
  (\E r \in R,d \in Dots : Send(r,d) \/ Deliver(r,d) \/ Drop(r,d) \/ Replay(r,d) \/ Incorporate(r,d)) \/
  (\E r \in R,m \in M : Reclaim(r,m))
SerialSpec == Init /\ [][SerialNext]_vars
NoConcurrency == \A d,q \in Dots : d=q \/ InPast(d,E(q)) \/ InPast(q,E(d))
=============================================================================
