------------------------------ MODULE Retention -----------------------------
EXTENDS Naturals, FiniteSets, TLC
CONSTANTS R, Fault
VARIABLES a,d,p,safe,everD,v1,v2,created1,created2,ack1,ack2,out1,out2,
          cert,certSeen,again,acceptedEvidence
vars == <<a,d,p,safe,everD,v1,v2,created1,created2,ack1,ack2,out1,out2,cert,certSeen,again,acceptedEvidence>>
Init == /\ a={} /\ d={} /\ p={} /\ safe={} /\ everD={}
        /\ v1=[r \in R |-> 0] /\ v2=[r \in R |-> 0]
        /\ ack1=[r \in R |-> 0] /\ ack2=[r \in R |-> 0]
        /\ created1=0 /\ created2=FALSE /\ out1={} /\ out2=FALSE
        /\ cert=FALSE /\ certSeen={} /\ again={} /\ acceptedEvidence={}
AdmitOriginal ==
  /\ created1=0 /\ created1'=1 /\ v1'=[v1 EXCEPT ![1]=1]
  /\ a'=a \cup {1} /\ p'=p \cup {1} /\ out1'=out1 \cup {1}
  /\ UNCHANGED <<d,safe,everD,v2,created2,ack1,ack2,out2,cert,certSeen,again,acceptedEvidence>>
DeleteOriginal ==
  /\ created1=1 /\ created1'=2 /\ v1'=[v1 EXCEPT ![1]=2]
  /\ d'=d \cup {1} /\ everD'=everD \cup {1} /\ out1'=out1 \cup {2}
  /\ UNCHANGED <<a,p,safe,v2,created2,ack1,ack2,out2,cert,certSeen,again,acceptedEvidence>>
AdmitDuplicate ==
  /\ ~created2 /\ created2'=TRUE /\ v2'=[v2 EXCEPT ![2]=1]
  /\ a'=a \cup {2} /\ p'=(IF 2 \in safe THEN p ELSE p \cup {2}) /\ out2'=TRUE
  /\ UNCHANGED <<d,safe,everD,v1,created1,ack1,ack2,out1,cert,certSeen,again,acceptedEvidence>>
ApplyOriginal(r) ==
  /\ r#1 /\ created1>=1 /\ v1[r]=0 /\ (r \in d \/ r \in p \/ 1 \in p)
  /\ a'=a \cup {r} /\ p'=(IF r \in d THEN p ELSE p \cup {r})
  /\ v1'=[v1 EXCEPT ![r]=1]
  /\ UNCHANGED <<d,safe,everD,v2,created1,created2,ack1,ack2,out1,out2,cert,certSeen,again,acceptedEvidence>>
ApplyDelete(r) ==
  /\ r#1 /\ created1=2 /\ v1[r]=1
  /\ d'=d \cup {r} /\ everD'=everD \cup {r} /\ v1'=[v1 EXCEPT ![r]=2]
  /\ UNCHANGED <<a,p,safe,v2,created1,created2,ack1,ack2,out1,out2,cert,certSeen,again,acceptedEvidence>>
ApplyDuplicate(r) ==
  /\ r#2 /\ created2 /\ v2[r]=0 /\ (r \in d \/ r \in p \/ 2 \in p)
  /\ a'=a \cup {r} /\ p'=(IF r \in d THEN p ELSE p \cup {r})
  /\ v2'=[v2 EXCEPT ![r]=1]
  /\ UNCHANGED <<d,safe,everD,v1,created1,created2,ack1,ack2,out1,out2,cert,certSeen,again,acceptedEvidence>>
Receipt1(r,n) ==
  /\ r#1 /\ n \in 1..v1[r] /\ n>ack1[r] /\ ack1'=[ack1 EXCEPT ![r]=n]
  /\ UNCHANGED <<a,d,p,safe,everD,v1,v2,created1,created2,ack2,out1,out2,cert,certSeen,again,acceptedEvidence>>
Receipt2(r) ==
  /\ r#2 /\ v2[r]=1 /\ ack2[r]=0 /\ ack2'=[ack2 EXCEPT ![r]=1]
  /\ UNCHANGED <<a,d,p,safe,everD,v1,v2,created1,created2,ack1,out1,out2,cert,certSeen,again,acceptedEvidence>>
MakeCertificate ==
  /\ created1=2 /\ ~cert
  /\ ((\A r \in R \ {1} : ack1[r]=2) \/ Fault="earlyGC")
  /\ cert'=TRUE /\ certSeen'=certSeen \cup {1}
  /\ safe'=safe \cup {1} /\ p'=p \ {1}
  /\ UNCHANGED <<a,d,everD,v1,v2,created1,created2,ack1,ack2,out1,out2,again,acceptedEvidence>>
ApplyCertificate(r) ==
  /\ cert /\ r \notin certSeen /\ v1[r]=2
  /\ certSeen'=certSeen \cup {r} /\ safe'=safe \cup {r} /\ p'=p \ {r}
  /\ UNCHANGED <<a,d,everD,v1,v2,created1,created2,ack1,ack2,out1,out2,cert,again,acceptedEvidence>>
TrimOriginal(n) ==
  /\ n \in out1 /\ (\A r \in R \ {1} : ack1[r]>=n)
  /\ (n#2 \/ cert) /\ out1'=out1 \ {n}
  /\ UNCHANGED <<a,d,p,safe,everD,v1,v2,created1,created2,ack1,ack2,out2,cert,certSeen,again,acceptedEvidence>>
TrimDuplicate ==
  /\ out2 /\ (\A r \in R \ {2} : ack2[r]=1) /\ out2'=FALSE
  /\ UNCHANGED <<a,d,p,safe,everD,v1,v2,created1,created2,ack1,ack2,out1,cert,certSeen,again,acceptedEvidence>>
ExternalAgain(r) ==
  /\ r \in everD /\ r \notin again /\ again'=again \cup {r}
  /\ a'=a \cup {r} /\ p'=(IF r \in safe THEN p ELSE p \cup {r})
  /\ UNCHANGED <<d,safe,everD,v1,v2,created1,created2,ack1,ack2,out1,out2,cert,certSeen,acceptedEvidence>>
Forget(r) ==
  /\ Fault="forgetDelete" /\ r \in safe \cap d /\ d'=d \ {r}
  /\ UNCHANGED <<a,p,safe,everD,v1,v2,created1,created2,ack1,ack2,out1,out2,cert,certSeen,again,acceptedEvidence>>
EarlyRelease(r) ==
  /\ r \in {1,2} /\ r \in d /\ r \in p
  /\ ((r=1 /\ created1>=1 /\ (\A q \in R \ {1} : ack1[q]>=1)) \/
       (r=2 /\ created2 /\ (\A q \in R \ {2} : ack2[q]=1)) \/ Fault="earlyAccepted")
  /\ p'=p \ {r} /\ safe'=safe \cup {r} /\ acceptedEvidence'=acceptedEvidence \cup {r}
  /\ UNCHANGED <<a,d,everD,v1,v2,created1,created2,ack1,ack2,out1,out2,cert,certSeen,again>>
Next == AdmitOriginal \/ DeleteOriginal \/ AdmitDuplicate \/ MakeCertificate \/ TrimDuplicate \/
  (\E r \in R : ApplyOriginal(r) \/ ApplyDelete(r) \/ ApplyDuplicate(r) \/
      Receipt2(r) \/ ApplyCertificate(r) \/ ExternalAgain(r) \/ Forget(r) \/ EarlyRelease(r)) \/
  (\E r \in R,n \in {1,2} : Receipt1(r,n)) \/ (\E n \in {1,2} : TrimOriginal(n))
Spec == Init /\ [][Next]_vars
FairSpec == Spec /\ WF_vars(MakeCertificate) /\ WF_vars(TrimDuplicate) /\
  (\A r \in R : WF_vars(ApplyOriginal(r)) /\ WF_vars(ApplyDelete(r)) /\
    WF_vars(ApplyDuplicate(r)) /\ WF_vars(Receipt2(r)) /\ WF_vars(ApplyCertificate(r)) /\ WF_vars(EarlyRelease(r))) /\
  (\A r \in R,n \in {1,2} : WF_vars(Receipt1(r,n))) /\
  (\A n \in {1,2} : WF_vars(TrimOriginal(n)))
TypeOK == /\ a \subseteq R /\ d \subseteq R /\ p \subseteq R /\ safe \subseteq R
          /\ v1 \in [R -> 0..2] /\ v2 \in [R -> 0..1]
          /\ out1 \subseteq {1,2} /\ certSeen \subseteq R
VisiblePayload == a \ d \subseteq p
PermanentDeletion == everD \subseteq d
CertificateTruth == cert => d=R
ReceiptTruth == \A r \in R : ack1[r]<=v1[r] /\ ack2[r]<=v2[r]
HeaderResponsibility ==
  /\ (\A n \in 1..created1 : (\E r \in R : v1[r]<n) => n \in out1)
  /\ ((created2 /\ (\E r \in R : v2[r]=0)) => out2)
PayloadResponsibility ==
  /\ ((created1>=1 /\ (\E r \in R : v1[r]=0 /\ r \notin d \cup p)) => 1 \in p)
  /\ ((created2 /\ (\E r \in R : v2[r]=0 /\ r \notin d \cup p)) => 2 \in p)
SafeOmission == safe \subseteq d /\ safe \cap p={}
AcceptedEvidenceTruth == acceptedEvidence#{} => a=R
NoEarlyWitness == ~(acceptedEvidence#{} /\ d#R)
Progress ==
  /\ \A n \in {1,2} : (created1>=n) ~> (\A r \in R : v1[r]>=n)
  /\ created2 ~> (\A r \in R : v2[r]=1)
  /\ (created1=2) ~> (safe=R)
=============================================================================
