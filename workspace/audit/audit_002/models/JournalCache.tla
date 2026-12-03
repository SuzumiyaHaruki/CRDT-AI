------------------------------ MODULE JournalCache ------------------------------
EXTENDS Naturals, Sequences, FiniteSets, TLC
CONSTANTS Limits, MaxAdds, Fault
R == {1,2}
Vectors == [R -> 0..1]
Cover(a,b) == \A r \in R : a[r]>=b[r]
Certificates == {p \in [base:Vectors, ending:Vectors, delta:SUBSET {1}] :
                  Cover(p.ending,p.base) /\ p.ending#p.base}
VectorCost(v) == 2+2*Cardinality({r \in R:v[r]>0})
Charge(p) == 6+VectorCost(p.base)+VectorCost(p.ending)+2+Cardinality(p.delta)
RECURSIVE Sum(_)
Sum(q) == IF Len(q)=0 THEN 0 ELSE Charge(Head(q))+Sum(Tail(q))
RECURSIVE Trim(_,_)
Trim(q,room) == IF Sum(q)<=room THEN q ELSE Trim(Tail(q),room)
Leaf(p) == [base|->p.base,ending|->p.ending,delta|->p.delta,parts|-><<p>>]
CanJoin(q,p) == Len(q)>0 /\
   (Fault="DropFields" \/ (q[Len(q)].delta={} /\ p.delta={})) /\
   (Fault="SkipAdjacency" \/ q[Len(q)].ending=p.base)
Combined(q,p) == [base|->q[Len(q)].base,ending|->p.ending,delta|->{},
                   parts|->q[Len(q)].parts \o <<p>>]
Prefix(q) == SubSeq(q,1,Len(q)-1)
Stored(q,p,limit) == IF CanJoin(q,p) /\ Charge(Combined(q,p))<=limit
   THEN Append(Trim(Prefix(q),limit-Charge(Combined(q,p))),Combined(q,p))
   ELSE IF Charge(p)>limit /\ Fault#"IgnoreBudget" THEN q
   ELSE IF Charge(p)>limit THEN Append(q,Leaf(p))
   ELSE Append(Trim(q,limit-Charge(p)),Leaf(p))
VARIABLES journal, charged, captured, captureExpected, capturedOnce, adds, limit, benefit
vars == <<journal,charged,captured,captureExpected,capturedOnce,adds,limit,benefit>>
Init == /\ journal = <<>> /\ charged=0 /\ captured = <<>> /\ captureExpected = <<>>
        /\ capturedOnce=FALSE /\ adds=0 /\ limit \in Limits /\ benefit=FALSE
Insert(p) ==
 /\ adds<MaxAdds /\ p \in Certificates
 /\ journal'=Stored(journal,p,limit) /\ charged'=Sum(journal')
 /\ captured'=(IF Fault="MutateCapture" /\ capturedOnce /\ CanJoin(journal,p)
               THEN Append(captured,Leaf(p)) ELSE captured)
 /\ benefit'=(benefit \/ (CanJoin(journal,p) /\ Charge(p)>limit
                          /\ Charge(Combined(journal,p))<=limit))
 /\ adds'=adds+1 /\ UNCHANGED <<captureExpected,capturedOnce,limit>>
Capture == /\ ~capturedOnce /\ captured'=journal /\ captureExpected'=journal
           /\ capturedOnce'=TRUE /\ UNCHANGED <<journal,charged,adds,limit,benefit>>
Next == (\E p \in Certificates:Insert(p)) \/ Capture
Spec == Init /\ [][Next]_vars
Sound(p) ==
 /\ Len(p.parts)>0 /\ p.base=Head(p.parts).base /\ p.ending=p.parts[Len(p.parts)].ending
 /\ IF Len(p.parts)=1 THEN p.delta=Head(p.parts).delta ELSE
       /\ p.delta={} /\ \A j \in 1..Len(p.parts):p.parts[j].delta={}
       /\ \A j \in 1..(Len(p.parts)-1):p.parts[j].ending=p.parts[j+1].base
Safety == /\ charged=Sum(journal) /\ charged<=limit
          /\ captured=captureExpected
          /\ \A j \in 1..Len(journal):Sound(journal[j])
NoBenefit == ~benefit
=============================================================================
