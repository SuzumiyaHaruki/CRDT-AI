----------------------------- MODULE TargetGraph ----------------------------
EXTENDS Naturals, FiniteSets, TLC
CONSTANTS Fault, Witness, KeepLatest
VARIABLES stored, closed, covered, facts, reference, pins, pending,
          latest, count, readyPromise, memoUsed
vars == <<stored,closed,covered,facts,reference,pins,pending,latest,count,readyPromise,memoUsed>>
Nodes == {1,2,3,4}
Children(n) == CASE n=3 -> {1,2} [] n=4 -> {1} [] OTHER -> {}
Reach(n) == CASE n=0 -> {} [] n=3 -> {1,2,3} [] n=4 -> {1,4} [] OTHER -> {n}
Values(n) == CASE n=1 -> {1} [] n=2 -> {3} [] n=3 -> {1,2,3} [] n=4 -> {1,2}
Init == /\ stored={1,2,3} /\ closed={1,2,3} /\ covered={} /\ facts={}
        /\ reference={} /\ pins={} /\ pending=0 /\ latest=0 /\ count=0
        /\ readyPromise=FALSE /\ memoUsed=FALSE
Request(root) ==
  /\ pending=0 /\ count<2 /\ root \in {3,4}
  /\ pending'=root /\ count'=count+1
  /\ pins'=IF Fault="skipCachedPin" /\ root \in closed THEN pins ELSE pins \cup {root}
  /\ readyPromise'=(root \in closed)
  /\ UNCHANGED <<stored,closed,covered,facts,reference,latest,memoUsed>>
Receive(n) ==
  /\ pending#0 /\ n \in Reach(pending) \ stored /\ stored'=stored \cup {n}
  /\ UNCHANGED <<closed,covered,facts,reference,pins,pending,latest,count,readyPromise,memoUsed>>
Close(n) ==
  /\ n \in stored \ closed /\ Children(n) \subseteq closed
  /\ closed'=closed \cup {n} /\ readyPromise'=(readyPromise \/ n=pending)
  /\ UNCHANGED <<stored,covered,facts,reference,pins,pending,latest,count,memoUsed>>
Process ==
  /\ pending#0 /\ pending \in closed
  /\ facts'=facts \cup (IF pending \in covered THEN {} ELSE Values(pending))
  /\ reference'=reference \cup Values(pending)
  /\ covered'=covered \cup Reach(pending)
  /\ latest'=(IF KeepLatest THEN pending ELSE 0) /\ pins'=pins \ {pending} /\ pending'=0
  /\ memoUsed'=(memoUsed \/ pending \in covered) /\ readyPromise'=FALSE
  /\ UNCHANGED <<stored,closed,count>>
Collect ==
  LET keep == Reach(latest) \cup UNION {Reach(n) : n \in pins}
  IN /\ stored'=stored \cap keep /\ closed'=closed \cap keep /\ covered'=covered \cap keep
  /\ UNCHANGED <<facts,reference,pins,pending,latest,count,readyPromise,memoUsed>>
BadMemo(n) ==
  /\ Fault="prematureMemo" /\ n \in closed \ covered /\ covered'=covered \cup {n}
  /\ UNCHANGED <<stored,closed,facts,reference,pins,pending,latest,count,readyPromise,memoUsed>>
Next == (\E root \in {3,4}:Request(root)) \/ Process \/ Collect \/
        (\E n \in Nodes : Receive(n) \/ Close(n) \/ BadMemo(n))
Spec == Init /\ [][Next]_vars
FairSpec == Spec /\ WF_vars(Process) /\
  (\A n \in Nodes : WF_vars(Receive(n)) /\ WF_vars(Close(n)))
TypeOK == /\ stored \subseteq Nodes /\ closed \subseteq Nodes /\ covered \subseteq Nodes
          /\ pins \subseteq Nodes /\ pending \in {0,3,4} /\ latest \in {0,3,4}
          /\ facts \subseteq {1,2,3} /\ reference \subseteq {1,2,3} /\ count \in 0..2
ClosureSound == \A n \in closed : Reach(n) \subseteq stored
MemoSound == \A n \in covered : Values(n) \subseteq facts
ExactTargets == facts=reference
ReadyPreserved == readyPromise => pending \in closed
EventualProcessing == (pending#0) ~> (pending=0)
NoWitness == ~(Witness="memoReuse" /\ memoUsed)
=============================================================================
