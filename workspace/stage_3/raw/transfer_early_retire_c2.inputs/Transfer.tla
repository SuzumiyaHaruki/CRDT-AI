------------------------------ MODULE Transfer ------------------------------
EXTENDS Naturals, FiniteSets, TLC
CONSTANTS Chunks, Fault
VARIABLES online, stable, offer, pending, requests, data, received,
          applied, receipt, known, retained, everOffered, churn
vars == <<online,stable,offer,pending,requests,data,received,applied,receipt,
          known,retained,everOffered,churn>>
Init == /\ online=TRUE /\ stable=FALSE /\ offer=FALSE /\ pending=FALSE
        /\ requests={} /\ data={} /\ received={} /\ applied=FALSE
        /\ receipt=FALSE /\ known=FALSE /\ retained=TRUE
        /\ everOffered=FALSE /\ churn=FALSE
Offer ==
  /\ online /\ ~known /\ ~offer /\ (Fault#"noRetry" \/ ~everOffered)
  /\ offer'=TRUE /\ everOffered'=TRUE
  /\ UNCHANGED <<online,stable,pending,requests,data,received,applied,receipt,known,retained,churn>>
ReceiveOffer ==
  /\ offer /\ online /\ offer'=FALSE
  /\ pending'=IF applied THEN pending ELSE TRUE
  /\ receipt'=IF applied THEN TRUE ELSE receipt
  /\ UNCHANGED <<online,stable,requests,data,received,applied,known,retained,everOffered,churn>>
Get(j) ==
  /\ pending /\ online /\ j \notin received /\ j \notin requests
  /\ (j=0 \/ 0 \in received)
  /\ requests'=requests \cup {j}
  /\ UNCHANGED <<online,stable,offer,pending,data,received,applied,receipt,known,retained,everOffered,churn>>
Serve(j) ==
  /\ j \in requests /\ online /\ retained
  /\ requests'=requests \ {j} /\ data'=data \cup {j}
  /\ UNCHANGED <<online,stable,offer,pending,received,applied,receipt,known,retained,everOffered,churn>>
ReceiveData(j) ==
  /\ j \in data /\ online
  /\ data'=data \ {j} /\ received'=received \cup {j}
  /\ UNCHANGED <<online,stable,offer,pending,requests,applied,receipt,known,retained,everOffered,churn>>
Apply ==
  /\ pending /\ received=Chunks /\ ~applied
  /\ applied'=TRUE /\ pending'=FALSE /\ receipt'=TRUE
  /\ UNCHANGED <<online,stable,offer,requests,data,received,known,retained,everOffered,churn>>
ReceiveReceipt ==
  /\ receipt /\ online /\ receipt'=FALSE /\ known'=TRUE
  /\ UNCHANGED <<online,stable,offer,pending,requests,data,received,applied,retained,everOffered,churn>>
Retire ==
  /\ retained /\ (known \/ (Fault="earlyRetire" /\ everOffered))
  /\ retained'=FALSE
  /\ UNCHANGED <<online,stable,offer,pending,requests,data,received,applied,receipt,known,everOffered,churn>>
LoseOffer == /\ offer /\ offer'=FALSE
  /\ UNCHANGED <<online,stable,pending,requests,data,received,applied,receipt,known,retained,everOffered,churn>>
LoseGet(j) == /\ j \in requests /\ requests'=requests \ {j}
  /\ UNCHANGED <<online,stable,offer,pending,data,received,applied,receipt,known,retained,everOffered,churn>>
LoseData(j) == /\ j \in data /\ data'=data \ {j}
  /\ UNCHANGED <<online,stable,offer,pending,requests,received,applied,receipt,known,retained,everOffered,churn>>
LoseReceipt == /\ receipt /\ receipt'=FALSE
  /\ UNCHANGED <<online,stable,offer,pending,requests,data,received,applied,known,retained,everOffered,churn>>
Toggle == /\ ~stable /\ online'=~online
  /\ UNCHANGED <<stable,offer,pending,requests,data,received,applied,receipt,known,retained,everOffered,churn>>
Heal == /\ ~stable /\ stable'=TRUE /\ online'=TRUE
  /\ UNCHANGED <<offer,pending,requests,data,received,applied,receipt,known,retained,everOffered,churn>>
OtherWork == /\ churn'=~churn
  /\ UNCHANGED <<online,stable,offer,pending,requests,data,received,applied,receipt,known,retained,everOffered>>
Next == Offer \/ ReceiveOffer \/ Apply \/ ReceiveReceipt \/ Retire \/
        LoseOffer \/ LoseReceipt \/ Toggle \/ Heal \/ OtherWork \/
        (\E j \in Chunks : Get(j) \/ Serve(j) \/ ReceiveData(j) \/ LoseGet(j) \/ LoseData(j))
Spec == Init /\ [][Next]_vars
FairSpec == Spec /\ WF_vars(Heal) /\ WF_vars(Offer) /\ SF_vars(ReceiveOffer)
  /\ WF_vars(Apply) /\ SF_vars(ReceiveReceipt) /\ WF_vars(Retire)
  /\ (\A j \in Chunks : WF_vars(Get(j)) /\ SF_vars(Serve(j)) /\ SF_vars(ReceiveData(j)))
TypeOK == /\ requests \subseteq Chunks /\ data \subseteq Chunks /\ received \subseteq Chunks
          /\ <<online,stable,offer,pending,applied,receipt,known,retained,everOffered,churn>> \in BOOLEAN \X BOOLEAN \X BOOLEAN \X BOOLEAN \X BOOLEAN \X BOOLEAN \X BOOLEAN \X BOOLEAN \X BOOLEAN \X BOOLEAN
AtomicObject == applied => received=Chunks
SoundReceipt == known => applied
RetainResponsibility == ~known => retained
EventuallyDone == <>applied /\ <>known /\ <>~retained
=============================================================================
