--------------------------- MODULE FixedTransfer ---------------------------
EXTENDS Naturals, FiniteSets, TLC
CONSTANTS Chunks, GoalOnline, Fault
VARIABLES stable, actual, clientReport, serverReport, phase,
          offered, received, captured, source, responseValue,
          applied, retained, pulse
vars == <<stable,actual,clientReport,serverReport,phase,offered,received,
          captured,source,responseValue,applied,retained,pulse>>
Init == /\ stable=FALSE /\ actual=TRUE
        /\ clientReport=TRUE /\ serverReport=TRUE /\ phase="wait"
        /\ offered={} /\ received={} /\ captured=0 /\ source=0
        /\ responseValue=0 /\ applied=FALSE /\ retained=TRUE /\ pulse=FALSE
Flap == /\ ~stable /\ actual'=~actual
        /\ UNCHANGED <<stable,clientReport,serverReport,phase,offered,received,
                       captured,source,responseValue,applied,retained,pulse>>
WrongReport == /\ ~stable
 /\ \E a,b \in BOOLEAN : clientReport'=a /\ serverReport'=b
 /\ UNCHANGED <<stable,actual,phase,offered,received,captured,source,responseValue,
                applied,retained,pulse>>
Stabilize == /\ ~stable /\ stable'=TRUE /\ actual'=GoalOnline
 /\ UNCHANGED <<clientReport,serverReport,phase,offered,received,captured,
                source,responseValue,applied,retained,pulse>>
Correct == /\ stable /\ (clientReport#actual \/ serverReport#actual)
 /\ clientReport'=actual /\ serverReport'=actual
 /\ UNCHANGED <<stable,actual,phase,offered,received,captured,source,responseValue,
                applied,retained,pulse>>
Start == /\ stable /\ actual /\ clientReport /\ serverReport /\ phase="wait"
 /\ phase'="transfer" /\ captured'=source /\ responseValue'=source
 /\ UNCHANGED <<stable,actual,clientReport,serverReport,offered,received,source,
                applied,retained,pulse>>
Offer(i) == /\ phase="transfer" /\ i \in Chunks
 /\ offered'=offered\cup{i}
 /\ UNCHANGED <<stable,actual,clientReport,serverReport,phase,received,captured,
                source,responseValue,applied,retained,pulse>>
Loss(i) == /\ i \in offered /\ offered'=offered\{i}
 /\ UNCHANGED <<stable,actual,clientReport,serverReport,phase,received,captured,
                source,responseValue,applied,retained,pulse>>
Deliver(i) == /\ phase="transfer" /\ actual /\ i \in offered
 /\ received'=received\cup{i}
 /\ UNCHANGED <<stable,actual,clientReport,serverReport,phase,offered,captured,
                source,responseValue,applied,retained,pulse>>
Publish == /\ phase="transfer" /\ received=Chunks
 /\ applied'=TRUE /\ phase'="done" /\ retained'=FALSE
 /\ UNCHANGED <<stable,actual,clientReport,serverReport,offered,received,
                captured,source,responseValue,pulse>>
Reclaim == /\ stable /\ ~serverReport /\ retained
 /\ retained'=FALSE
 /\ UNCHANGED <<stable,actual,clientReport,serverReport,phase,offered,received,
                captured,source,responseValue,applied,pulse>>
Noise == /\ source'=1-source /\ pulse'=~pulse
 /\ responseValue'=(IF Fault="MovingResponse" /\ phase="transfer" THEN 1-source ELSE responseValue)
 /\ UNCHANGED <<stable,actual,clientReport,serverReport,phase,offered,received,
                captured,applied,retained>>
Next == Flap \/ WrongReport \/ Stabilize \/ Correct \/ Start \/ Publish
        \/ Reclaim \/ Noise \/ (\E i \in Chunks: Offer(i) \/ Loss(i) \/ Deliver(i))
Spec == Init /\ [][Next]_vars /\ WF_vars(Stabilize) /\ WF_vars(Correct)
        /\ WF_vars(Start) /\ WF_vars(Publish) /\ WF_vars(Reclaim)
        /\ (\A i \in Chunks: WF_vars(Offer(i)) /\ SF_vars(Deliver(i)))
Safety == /\ received \subseteq Chunks
          /\ (phase="transfer" => responseValue=captured)
          /\ (applied => received=Chunks)
Progress == IF GoalOnline THEN <>applied ELSE <>~retained
=============================================================================
