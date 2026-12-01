-------------------------- MODULE EmptyCertificates --------------------------
EXTENDS Naturals, Sequences, FiniteSets, TLC
CONSTANTS R, Fault, Witness
VARIABLES v, ack, deleted, payload, retired, out, certLog, cv, certOut
vars == <<v,ack,deleted,payload,retired,out,certLog,cv,certOut>>
Messages == {1,2}
Roots == <<{}, {1}, {}, {2}, {}>>
Last == Len(Roots)
Prefix(n) == UNION {Roots[j] : j \in 1..n}
Init ==
  /\ v=[r \in R |-> IF r=1 THEN Last ELSE 0]
  /\ ack=[r \in R |-> IF r=1 THEN Last ELSE 0]
  /\ deleted=[r \in R |-> IF r=1 THEN Messages ELSE {}]
  /\ payload=[r \in R |-> Messages]
  /\ retired=0 /\ out=1..Last /\ certLog = << >>
  /\ cv=[r \in R |-> 0] /\ certOut={}
ApplyUpdate(r) ==
  /\ r#1 /\ v[r]<Last /\ v[r]+1 \in out
  /\ deleted'=[deleted EXCEPT ![r]=@ \cup Roots[v[r]+1]]
  /\ v'=[v EXCEPT ![r]=@+1]
  /\ UNCHANGED <<ack,payload,retired,out,certLog,cv,certOut>>
Receipt(r) ==
  /\ ack[r]<v[r] /\ ack'=[ack EXCEPT ![r]=v[r]]
  /\ UNCHANGED <<v,deleted,payload,retired,out,certLog,cv,certOut>>
Retire ==
  /\ retired<Last /\ \A r \in R : ack[r]>=retired+1
  /\ LET n==retired+1
         k==Len(certLog)+1
         emit==Roots[n]#{}
         q==[number |-> IF Fault="dotNumbers" THEN n ELSE k,
             deleteDot |-> n, target |-> Roots[n]]
     IN /\ retired'=n /\ out'=out \ {n}
        /\ certLog'=IF emit THEN Append(certLog,q) ELSE certLog
        /\ certOut'=IF emit THEN certOut \cup {k} ELSE certOut
        /\ cv'=IF emit THEN [cv EXCEPT ![1]=k] ELSE cv
        /\ payload'=IF emit THEN [payload EXCEPT ![1]=@ \ Roots[n]] ELSE payload
  /\ UNCHANGED <<v,ack,deleted>>
ApplyCertificate(r) ==
  /\ r#1 /\ cv[r]<Len(certLog)
  /\ LET k==cv[r]+1
         q==certLog[k]
     IN /\ k \in certOut /\ q.number=k /\ v[r]>=q.deleteDot
        /\ payload'=[payload EXCEPT ![r]=@ \ q.target]
        /\ cv'=[cv EXCEPT ![r]=k]
  /\ UNCHANGED <<v,ack,deleted,retired,out,certLog,certOut>>
RetireCertificate(k) ==
  /\ k \in certOut /\ \A r \in R : cv[r]>=k
  /\ certOut'=certOut \ {k}
  /\ UNCHANGED <<v,ack,deleted,payload,retired,out,certLog,cv>>
Next == Retire \/ (\E r \in R : ApplyUpdate(r) \/ Receipt(r) \/ ApplyCertificate(r)) \/
        (\E k \in 1..Last : RetireCertificate(k))
Spec == Init /\ [][Next]_vars
FairSpec == Spec /\ WF_vars(Retire) /\
  (\A r \in R : WF_vars(ApplyUpdate(r)) /\ WF_vars(Receipt(r)) /\ WF_vars(ApplyCertificate(r))) /\
  (\A k \in 1..Last : WF_vars(RetireCertificate(k)))
TypeOK == /\ v \in [R -> 0..Last] /\ ack \in [R -> 0..Last]
          /\ retired \in 0..Last /\ out \subseteq 1..Last
          /\ deleted \in [R -> SUBSET Messages] /\ payload \in [R -> SUBSET Messages]
          /\ cv \in [R -> 0..Len(certLog)] /\ certOut \subseteq 1..Len(certLog)
ExactDeletion == \A r \in R : deleted[r]=Prefix(v[r])
VisiblePayload == \A r \in R : Messages \ deleted[r] \subseteq payload[r]
ReceiptTruth == \A r \in R : ack[r]<=v[r]
CertificateTruth == \A j \in 1..Len(certLog) : \A r \in R : certLog[j].target \subseteq deleted[r]
Consecutive == \A j \in 1..Len(certLog) : certLog[j].number=j
NoEmptyCertificate == \A j \in 1..Len(certLog) : certLog[j].target#{}
ExactCertificates == {certLog[j].deleteDot : j \in 1..Len(certLog)} =
                    {n \in 1..retired : Roots[n]#{}}
RetainedObligations ==
  /\ \A n \in 1..Last : (\E r \in R : v[r]<n) => n \in out
  /\ \A j \in 1..Len(certLog) : (\E r \in R : cv[r]<j) => j \in certOut
Finished == retired=Last /\ certOut={} /\
            (\A r \in R : v[r]=Last /\ cv[r]=Len(certLog) /\ payload[r]={})
Progress == <>Finished
NoWitness == ~(Witness /\ retired=1 /\ Len(certLog)=0)
=============================================================================
