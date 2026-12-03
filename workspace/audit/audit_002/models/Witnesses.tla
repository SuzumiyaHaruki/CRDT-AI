---------------------------- MODULE Witnesses -----------------------------
EXTENDS ChatHistory
ThreeConcurrent == Len(ev)>=3 /\
  (\A i\in 1..3: ev[i].kind="add" /\ ev[i].context={}) /\
  Cardinality({ev[i].origin:i\in 1..3})=3 /\
  Cardinality(UNION {ev[i].add:i\in 1..3})>=2
NeverThreeConcurrent == ~ThreeConcurrent
NeverExternalAuto == ~\E i\in Ids(ev):ev[i].kind="add" /\ ev[i].ack#{}
NeverSyncAuto == ~\E i\in Ids(ev):ev[i].kind="auto"
ReminderOnly == \A i\in Ids(ev):ev[i].kind\in{"set","remclear"}
=============================================================================
