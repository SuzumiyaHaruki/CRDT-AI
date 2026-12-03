------------------------ MODULE ReminderCompression ------------------------
EXTENDS Naturals, FiniteSets, TLC
CONSTANTS R, MaxOps
C == {1,2}
Dots == R \X (1..MaxOps)
Max0(s) == IF s={} THEN 0 ELSE CHOOSE x\in s : \A y\in s:x>=y
Zero == [c\in C |-> [r\in R |-> 0]]
Join(a,b) == [c\in C |-> [r\in R |-> Max0({a[c][r],b[c][r]})]]
VARIABLES events, known, sets, cancels
vars == <<events,known,sets,cancels>>
Created == {d\in Dots:events[d].kind#"none"}
Flag(r,c) == \E o\in R:sets[r][c][o]>cancels[r][c][o]
Settings(r,c,o) == {d\in known[r]:events[d].kind="set" /\ events[d].c=c /\ d[1]=o}
Cancelled(r,c,o) == {d\in Settings(r,c,o):\E q\in known[r]:
                       events[q].kind="clear" /\ events[q].c=c /\ d\in events[q].ctx}
Init == /\ events=[d\in Dots |-> [kind|->"none",c|->0,ctx|->{}]]
        /\ known=[r\in R |-> {}]
        /\ sets=[r\in R |-> Zero] /\ cancels=sets
Local(r,c,k) ==
 LET n==1+Cardinality({d\in known[r]:d[1]=r})
     dot==<<r,n>>
 IN /\ Cardinality(Created)<MaxOps
    /\ (IF k="set" THEN ~Flag(r,c) ELSE Flag(r,c))
    /\ events'=[events EXCEPT ![dot]=[kind|->k,c|->c,ctx|->known[r]]]
    /\ known'=[known EXCEPT ![r]=@\cup{dot}]
    /\ sets'=(IF k="set" THEN [sets EXCEPT ![r][c][r]=n] ELSE sets)
    /\ cancels'=(IF k="clear" THEN [cancels EXCEPT ![r][c]=sets[r][c]] ELSE cancels)
Merge(s,d) ==
 /\ s#d /\ known'=[known EXCEPT ![d]=@\cup known[s]]
 /\ sets'=[sets EXCEPT ![d]=Join(@,sets[s])]
 /\ cancels'=[cancels EXCEPT ![d]=Join(@,cancels[s])]
 /\ UNCHANGED events
Next == (\E r\in R,c\in C,k\in {"set","clear"}:Local(r,c,k))
        \/ (\E s,d\in R:Merge(s,d))
Spec == Init /\ [][Next]_vars
Safety == /\ \A r\in R:\A d\in known[r]:events[d].ctx\subseteq known[r]
          /\ \A r\in R,c\in C,o\in R:
              sets[r][c][o]=Max0({d[2]:d\in Settings(r,c,o)})
              /\ cancels[r][c][o]=Max0({d[2]:d\in Cancelled(r,c,o)})
          /\ \A r\in R,c\in C:Flag(r,c)=
                (\E o\in R:Settings(r,c,o)\Cancelled(r,c,o)#{})
Symmetry == Permutations(R)
=============================================================================
