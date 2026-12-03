---------------------- MODULE OptimizationRefinement ----------------------
EXTENDS Naturals, Sequences, FiniteSets, TLC
CONSTANTS Mode, Fault
R == {1,2}
Keys == {1,2,3}
Words == <<"a","aa","ab","b">>
Zero == [r\in R |-> 0]
Absent == 4
VARIABLES base, ending, source, chosen, flags, old, edits, entryA, entryB, entryC
vars == <<base,ending,source,chosen,flags,old,edits,entryA,entryB,entryC>>
Cover(a,b) == \A r\in R:a[r]>=b[r]
Inc == [r\in R |-> ending[r]-base[r]]
Deficit == [r\in R |-> ending[r]-source[r]]
DecodedEnd == [r\in R |-> (IF Fault="DropBase" THEN 0 ELSE base[r])+Inc[r]]
DecodedSource == [r\in R |-> DecodedEnd[r]-Deficit[r]]
Min(s) == CHOOSE n\in s:\A j\in s:n<=j
Range(q) == {q[i]:i\in 1..Len(q)}
Common(a,b) == CHOOSE n\in 0..Min({Len(a),Len(b)}):
    SubSeq(a,1,n)=SubSeq(b,1,n) /\
    \A j\in 0..Min({Len(a),Len(b)}):SubSeq(a,1,j)=SubSeq(b,1,j)=>j<=n
Ids == SelectSeq(Words,LAMBDA w:w\in chosen)
Packed == [i\in 1..Len(Ids) |->
    LET prev==IF i=1 THEN "" ELSE Ids[i-1]
        n==Common(prev,Ids[i])
    IN [prefix|->n,suffix|->SubSeq(Ids[i],n+1,Len(Ids[i])),mask|->flags[Ids[i]]]]
RECURSIVE Unpack(_)
Unpack(i) == IF i=0 THEN "" ELSE
    LET n==Packed[i].prefix IN
      SubSeq(Unpack(i-1),1,IF Fault="BadPrefix" /\ n>0 THEN n-1 ELSE n) \o Packed[i].suffix
BitJoin(a,b) == (IF a%2=1 \/ b%2=1 THEN 1 ELSE 0)
                + (IF a\div 2=1 \/ b\div 2=1 THEN 2 ELSE 0)
J(a,b) == IF a=Absent THEN b ELSE IF b=Absent THEN a ELSE BitJoin(a,b)
Rows(f) == SelectSeq([k\in 1..3 |-> [key|->k,val|->f[k]]],LAMBDA row:row.val#Absent)
RECURSIVE Merge(_,_)
Merge(a,b) == IF Len(a)=0 THEN b ELSE IF Len(b)=0 THEN
               (IF Fault="DropUntouched" THEN <<>> ELSE a)
 ELSE IF Head(a).key<Head(b).key THEN
       (IF Fault="DropUntouched" THEN Merge(Tail(a),b) ELSE <<Head(a)>>\o Merge(Tail(a),b))
 ELSE IF Head(b).key<Head(a).key THEN <<Head(b)>>\o Merge(a,Tail(b))
 ELSE <<[key|->Head(a).key,val|->J(Head(a).val,Head(b).val)]>>\o Merge(Tail(a),Tail(b))
Bulk == Merge(Rows(old),Rows(edits))
Look(rows,k) == IF \E i\in 1..Len(rows):rows[i].key=k
 THEN (CHOOSE row\in {rows[i]:i\in 1..Len(rows)}:row.key=k).val ELSE Absent
Ack(x) == IF x=0 THEN 0 ELSE (x-1)%2
Dead(x) == x#0 /\ ((x-1)\div 2)%2=1
Hint(x) == IF x=0 THEN 0 ELSE (x-1)\div 4
Normalize(x) == IF Dead(x) THEN 3+Ack(x) ELSE x
RawJoin(x,y) == IF x=0 THEN y ELSE IF y=0 THEN x ELSE
  1 + (IF Ack(x)=1 \/ Ack(y)=1 THEN 1 ELSE 0)
    + (IF Dead(x) \/ Dead(y) THEN 2 ELSE 0) + 4*Min({Hint(x),Hint(y)})
CompactJoin(x,y) == IF Fault="ReviveDead" /\ Dead(x) /\ ~Dead(y) /\ y#0
                   THEN y ELSE Normalize(RawJoin(x,y))
Init ==
 /\ IF Mode="tombstones" THEN entryA\in 0..8 /\ entryB\in 0..8 /\ entryC\in 0..8
     ELSE entryA=0 /\ entryB=0 /\ entryC=0
 /\ IF Mode="vectors" THEN
       /\ base\in [R->0..2] /\ ending\in [R->0..2] /\ source\in [R->0..2]
       /\ Cover(ending,base) /\ Cover(ending,source)
       /\ chosen={} /\ flags=[w\in Range(Words)|->0]
       /\ old=[k\in Keys|->Absent] /\ edits=old
     ELSE IF Mode="rows" THEN
       /\ base=Zero /\ ending=Zero /\ source=Zero
       /\ chosen\in SUBSET Range(Words) /\ flags\in [Range(Words)->0..3]
       /\ old=[k\in Keys|->Absent] /\ edits=old
     ELSE IF Mode="bulk" THEN
       /\ base=Zero /\ ending=Zero /\ source=Zero
       /\ chosen={} /\ flags=[w\in Range(Words)|->0]
       /\ old\in [Keys->0..4] /\ edits\in [Keys->0..4]
     ELSE
       /\ base=Zero /\ ending=Zero /\ source=Zero
       /\ chosen={} /\ flags=[w\in Range(Words)|->0]
       /\ old=[k\in Keys|->Absent] /\ edits=old
Spec == Init /\ [][UNCHANGED vars]_vars
VectorRoundTrip == DecodedEnd=ending /\ DecodedSource=source
RowRoundTrip == \A i\in 1..Len(Ids):Unpack(i)=Ids[i]
 /\ Packed[i].mask%2=flags[Ids[i]]%2 /\ Packed[i].mask\div 2=flags[Ids[i]]\div 2
BulkEquivalent == /\ \A k\in Keys:Look(Bulk,k)=J(old[k],edits[k])
                  /\ \A i\in 1..(Len(Bulk)-1):Bulk[i].key<Bulk[i+1].key
TombstoneRefinement ==
 /\ CompactJoin(Normalize(entryA),Normalize(entryB))=Normalize(RawJoin(entryA,entryB))
 /\ CompactJoin(Normalize(entryA),Normalize(entryB))=CompactJoin(Normalize(entryB),Normalize(entryA))
 /\ CompactJoin(CompactJoin(Normalize(entryA),Normalize(entryB)),Normalize(entryC))=
       CompactJoin(Normalize(entryA),CompactJoin(Normalize(entryB),Normalize(entryC)))
 /\ CompactJoin(Normalize(entryA),Normalize(entryA))=Normalize(entryA)
 /\ ((Dead(entryA) \/ Dead(entryB)) => Dead(CompactJoin(Normalize(entryA),Normalize(entryB))))
Safety == VectorRoundTrip /\ RowRoundTrip /\ BulkEquivalent /\ TombstoneRefinement
=============================================================================
