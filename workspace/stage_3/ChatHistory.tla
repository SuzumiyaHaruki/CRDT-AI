--------------------------- MODULE ChatHistory ---------------------------
EXTENDS Naturals, FiniteSets, Sequences, TLC
\* Requirements 1.9; experiment 2; run stage_3_001; algorithm stage_2_001.
\* Event-level abstraction: complete immutable packets; publication includes
\* any fresh local acknowledgement. Wire fragmentation is proved separately.
CONSTANTS NR, NM, MaxUser, Mode, Cases
R == 1..NR
C == 1..2
M == 1..NM
MC(m) == IF m = 3 THEN 2 ELSE 1
Incoming == M \ {2}
MaxSeq == MaxUser + NM
Dots == R \X (1..MaxSeq)
Zero == [r \in R |-> 0]
Kinds == {"admit", "open", "auto", "delete", "bulk", "set", "clear"}
VARIABLES log, have, clock, seq, active, payload, ready, online, stable,
          duplicate, users, step, test, scope
vars == <<log, have, clock, seq, active, payload, ready, online, stable,
          duplicate, users, step, test, scope>>
Used == DOMAIN log
Max2(a,b) == IF a >= b THEN a ELSE b
Join(a,b) == [r \in R |-> Max2(a[r],b[r])]
Stamp(e) == [e.ctx EXCEPT ![e.id[1]] = e.id[2]]
Targets(I,L,ks,c) == UNION {L[d].targets : d \in {x \in I : L[x].kind \in ks /\ L[x].c = c}}
Admitted(I,L,c) == Targets(I,L,{"admit"},c)
Deleted(I,L,c) == Targets(I,L,{"delete","bulk"},c)
Acked(I,L,c) == Targets(I,L,{"open","auto"},c)
Visible(I,L,c) == Admitted(I,L,c) \ Deleted(I,L,c)
Unread(I,L,c) == Cardinality((Visible(I,L,c) \cap Incoming) \ Acked(I,L,c))
Before(s,q,L) == s[2] <= L[q].ctx[s[1]]
Reminder(I,L,c) == \E s \in I :
  /\ L[s].kind = "set" /\ L[s].c = c
  /\ ~\E q \in I : L[q].kind = "clear" /\ L[q].c = c /\ Before(s,q,L)
AbstractReminder(I,L,c) == \E s \in I :
  /\ L[s].kind = "set" /\ L[s].c = c
  /\ ~\E q \in I : L[q].kind = "clear" /\ L[q].c = c /\ s \in L[q].past
History(I,L,c) == LET V == Visible(I,L,c) IN
  [i \in 1..Cardinality(V) |-> CHOOSE m \in V : Cardinality({x \in V : x < m}) = i-1]
Obs(I,L,c) == <<History(I,L,c),Unread(I,L,c),Reminder(I,L,c)>>
Past(I,L) == I \cup UNION {L[d].past : d \in I}
Event(r,n,k,kind,c,T,past,snap,trig,a) ==
  [id |-> <<r,n>>, ctx |-> k, kind |-> kind, c |-> c, targets |-> T,
   past |-> past, snapshot |-> snap, trigger |-> trig, opened |-> a]
New(r,kind,c,T) == Event(r,seq[r]+1,clock[r],kind,c,T,
  Past(have[r],log),Visible(have[r],log,c),<<0,0>>,active[r])

Init ==
  /\ log = [d \in {} |-> 0]
  /\ have = [r \in R |-> {}] /\ clock = [r \in R |-> Zero]
  /\ seq = [r \in R |-> 0] /\ active = [r \in R |-> 0]
  /\ payload = [r \in R |-> {}] /\ ready = [r \in R |-> {}]
  /\ online = R /\ stable = FALSE /\ duplicate = FALSE
  /\ users = 0 /\ step = 1 /\ test \in Cases /\ scope = {}

Publish(r,e,a) ==
  LET L1 == log @@ (e.id :> e)
      I1 == have[r] \cup {e.id}
      K1 == Join(clock[r],Stamp(e))
      n1 == IF e.id[1] = r THEN Max2(seq[r],e.id[2]) ELSE seq[r]
      fresh == (Visible(I1,L1,e.c) \ Visible(have[r],log,e.c)) \cap Incoming
      need == IF e.kind = "admit" /\ a = e.c
              THEN fresh \ Acked(I1,L1,e.c) ELSE {}
      ae == Event(r,n1+1,K1,"auto",e.c,need,Past(I1,L1),
                  Visible(I1,L1,e.c),e.id,a)
      L2 == IF need = {} THEN L1 ELSE L1 @@ (ae.id :> ae)
      I2 == IF need = {} THEN I1 ELSE I1 \cup {ae.id}
  IN /\ log' = L2
     /\ have' = [have EXCEPT ![r] = I2]
     /\ clock' = [clock EXCEPT ![r] = IF need = {} THEN K1 ELSE Stamp(ae)]
     /\ seq' = [seq EXCEPT ![r] = IF need = {} THEN n1 ELSE n1+1]
     /\ active' = [active EXCEPT ![r] = a]
     /\ payload' = [payload EXCEPT ![r] = IF e.kind = "admit"
                                          THEN @ \cup e.targets ELSE @]
     /\ scope' = {<<r,e.c>>}

LocalFrame == /\ users' = users+1
              /\ UNCHANGED <<ready,online,stable,duplicate>>
Emit(r,kind,c,T,a) == /\ users < MaxUser
                     /\ Publish(r,New(r,kind,c,T),a) /\ LocalFrame
Admit(r,m) == Emit(r,"admit",MC(m),{m},active[r])
Open(r,c) ==
  LET T == Visible(have[r],log,c) \cap Incoming IN
  /\ users < MaxUser
  /\ IF T # {} THEN Publish(r,New(r,"open",c,T),c)
     ELSE /\ active' = [active EXCEPT ![r] = c] /\ scope' = {<<r,c>>}
          /\ UNCHANGED <<log,have,clock,seq,payload>>
  /\ LocalFrame
Close(r) == /\ users < MaxUser /\ active[r] # 0
            /\ active' = [active EXCEPT ![r] = 0] /\ scope' = {}
            /\ UNCHANGED <<log,have,clock,seq,payload>> /\ LocalFrame
Delete(r,c,m) == /\ m \in Visible(have[r],log,c)
                 /\ Emit(r,"delete",c,{m},active[r])
ClearHistory(r,c) ==
  LET T == Visible(have[r],log,c) IN
  /\ users < MaxUser
  /\ IF T # {} THEN Publish(r,New(r,"bulk",c,T),active[r])
     ELSE /\ scope' = {} /\ UNCHANGED <<log,have,clock,seq,active,payload>>
  /\ LocalFrame
SetReminder(r,c) == /\ ~Reminder(have[r],log,c)
                    /\ Emit(r,"set",c,{},active[r])
ClearReminder(r,c) == /\ Reminder(have[r],log,c)
                      /\ Emit(r,"clear",c,{},active[r])
Deliver(r,d) ==
  /\ d \in Used /\ r \in online
  /\ \E s \in online : d \in have[s]
  /\ ready' = [ready EXCEPT ![r] = IF d \in have[r] THEN @ ELSE @ \cup {d}]
  /\ duplicate' = IF d \in have[r] \/ d \in ready[r] THEN ~duplicate ELSE duplicate
  /\ scope' = {}
  /\ UNCHANGED <<log,have,clock,seq,active,payload,online,stable,users>>
Apply(r,d) ==
  /\ d \in ready[r] /\ d \notin have[r]
  /\ Publish(r,log[d],active[r])
  /\ ready' = [ready EXCEPT ![r] = @ \ {d}]
  /\ UNCHANGED <<online,stable,duplicate,users>>
Toggle(r) ==
  /\ ~stable /\ online' = IF r \in online THEN online \ {r} ELSE online \cup {r}
  /\ scope' = {}
  /\ UNCHANGED <<log,have,clock,seq,active,payload,ready,stable,duplicate,users>>
Heal == /\ ~stable /\ stable' = TRUE /\ online' = R /\ scope' = {}
        /\ UNCHANGED <<log,have,clock,seq,active,payload,ready,duplicate,users>>
Local == \E r \in R :
  \/ (\E m \in M : Admit(r,m))
  \/ Close(r)
  \/ (\E c \in C : Open(r,c) \/ ClearHistory(r,c) \/ SetReminder(r,c)
                   \/ ClearReminder(r,c) \/ (\E m \in M : Delete(r,c,m)))
Network == (\E r \in R : Toggle(r)) \/ Heal
           \/ (\E r \in R,d \in Used : Deliver(r,d) \/ Apply(r,d))

\* Deterministic business schedules; network steps still separate publication.
\* Values are operation tags and arguments; delivery/apply use literal dots.
Schedules == <<
  <<<<"open",1,1>>,<<"admit",2,1>>,<<"deliver",1,2,1>>,
          <<"apply",1,2,1>>,<<"admit",2,2>>,<<"admit",3,3>>,
          <<"open",1,2>>,<<"deliver",1,3,1>>,<<"apply",1,3,1>>>>,
  <<<<"open",1,1>>,<<"admit",2,1>>,<<"deliver",1,2,1>>,
          <<"close",1>>,<<"apply",1,2,1>>,<<"deliver",1,2,1>>,
          <<"admit",3,1>>,<<"admit",2,2>>>>,
  <<<<"admit",1,1>>,<<"admit",1,2>>,<<"bulk",1,1>>,
          <<"admit",3,3>>,<<"deliver",2,1,3>>,<<"apply",2,1,3>>,
          <<"deliver",2,1,1>>,<<"apply",2,1,1>>,
          <<"deliver",2,1,2>>,<<"apply",2,1,2>>>>,
  <<<<"set",1,1>>,<<"deliver",2,1,1>>,<<"apply",2,1,1>>,
          <<"clear",1,1>>,<<"set",1,1>>,<<"clear",2,1>>,
          <<"deliver",3,2,1>>,<<"apply",3,2,1>>,
          <<"deliver",3,1,3>>,<<"apply",3,1,3>>,
          <<"deliver",3,1,2>>,<<"apply",3,1,2>>,
          <<"deliver",3,1,1>>,<<"apply",3,1,1>>>>,
  <<<<"set",1,1>>,<<"deliver",2,1,1>>,<<"apply",2,1,1>>,
          <<"admit",2,3>>,<<"set",3,1>>,<<"deliver",3,2,1>>,
          <<"apply",3,2,1>>,<<"clear",3,1>>,
          <<"deliver",3,1,1>>,<<"apply",3,1,1>>>>,
  <<<<"open",1,1>>,<<"toggle",1>>,<<"admit",1,1>>,
          <<"toggle",1>>,<<"deliver",2,1,1>>,<<"apply",2,1,1>>,
          <<"deliver",2,1,2>>,<<"apply",2,1,2>>,<<"deliver",2,1,2>>,
          <<"delete",2,1,1>>,<<"toggle",1>>,<<"toggle",1>>,
          <<"deliver",1,2,1>>,<<"apply",1,2,1>>,
          <<"deliver",1,1,1>>,<<"admit",3,2>>>>,
  <<<<"admit",1,1>>,<<"admit",1,4>>,<<"open",1,1>>,
          <<"bulk",1,1>>,<<"admit",3,3>>,<<"deliver",2,1,4>>,
          <<"apply",2,1,4>>,<<"deliver",2,1,3>>,<<"apply",2,1,3>>>>,
  <<<<"admit",1,4>>,<<"open",1,1>>,<<"close",1>>,<<"bulk",1,1>>,
     <<"admit",3,1>>,<<"admit",3,2>>,<<"deliver",1,3,1>>,
     <<"apply",1,3,1>>,<<"open",1,2>>>>,
  <<<<"admit",1,1>>,<<"admit",1,2>>,<<"deliver",2,1,2>>,
     <<"apply",2,1,2>>,<<"admit",2,4>>,<<"deliver",3,2,1>>,
     <<"apply",3,2,1>>,<<"open",3,1>>,<<"bulk",1,1>>,
     <<"bulk",2,1>>,<<"admit",3,3>>>> >>
Script == Schedules[test]
Done == step > Len(Script)
Scheduled == LET a == Script[step] IN CASE
  a[1] = "admit" -> Admit(a[2],a[3]) [] a[1] = "open" -> Open(a[2],a[3])
  [] a[1] = "close" -> Close(a[2]) [] a[1] = "bulk" -> ClearHistory(a[2],a[3])
  [] a[1] = "set" -> SetReminder(a[2],a[3])
  [] a[1] = "clear" -> ClearReminder(a[2],a[3])
  [] a[1] = "delete" -> Delete(a[2],a[3],a[4])
  [] a[1] = "toggle" -> Toggle(a[2])
  [] a[1] = "deliver" -> Deliver(a[2],<<a[3],a[4]>>)
  [] a[1] = "apply" -> Apply(a[2],<<a[3],a[4]>>)
Pending == {p \in R \X Used : p[2] \notin have[p[1]]}
Rank(p) == (p[1]-1)*NR*MaxSeq + (p[2][1]-1)*MaxSeq + p[2][2]
Drain ==
  /\ Pending # {}
  /\ LET p == CHOOSE x \in Pending : \A y \in Pending : Rank(x) <= Rank(y)
     IN IF p[2] \in ready[p[1]] THEN Apply(p[1],p[2]) ELSE Deliver(p[1],p[2])
ScriptProgress == IF ~Done THEN Scheduled /\ step' = step+1
                  ELSE (Heal \/ (stable /\ Drain)) /\ UNCHANGED step
Next == /\ UNCHANGED test
        /\ IF Mode = "script" THEN ScriptProgress
           ELSE (Local \/ Network) /\ UNCHANGED step
Fair == IF Mode = "script" THEN WF_vars(ScriptProgress /\ UNCHANGED test)
        ELSE /\ WF_vars(Heal /\ UNCHANGED <<step,test>>)
             /\ \A r \in R,d \in Dots : WF_vars(Deliver(r,d) /\ UNCHANGED <<step,test>>)
             /\ \A r \in R,d \in Dots : WF_vars(Apply(r,d) /\ UNCHANGED <<step,test>>)
Spec == Init /\ [][Next]_vars /\ Fair

TypeOK == /\ Used \subseteq Dots /\ have \in [R -> SUBSET Used]
          /\ ready \in [R -> SUBSET Used] /\ active \in [R -> 0..2]
          /\ seq \in [R -> 0..MaxSeq] /\ payload \in [R -> SUBSET M]
          /\ online \subseteq R /\ users \in 0..MaxUser
          /\ \A d \in Used : log[d].kind \in Kinds /\ log[d].targets \subseteq M
ActiveZero == \A r \in R : active[r] # 0 => Unread(have[r],log,active[r]) = 0
PayloadExact == \A r \in R : payload[r] = UNION {Admitted(have[r],log,c) : c \in C}
CausalExact == \A x,y \in Used : Before(x,y,log) <=> x \in log[y].past
ClockExact == \A r \in R :
  /\ clock[r][r] = seq[r]
  /\ \A s \in R : clock[r][s] =
      CHOOSE n \in 0..MaxSeq :
        /\ \A d \in have[r] : Stamp(log[d])[s] <= n
        /\ n = 0 \/ \E d \in have[r] : Stamp(log[d])[s] = n
AbstractAgreement == \A r \in R,c \in C : Reminder(have[r],log,c) = AbstractReminder(have[r],log,c)
Convergence == \A r,s \in R : have[r] = have[s] =>
                 \A c \in C : Obs(have[r],log,c) = Obs(have[s],log,c)
TargetValidity == \A d \in Used : LET e == log[d] IN
  /\ \A m \in e.targets : MC(m) = e.c
  /\ (e.kind = "open" => e.targets = e.snapshot \cap Incoming)
  /\ (e.kind = "bulk" => e.targets = e.snapshot)
  /\ (e.kind = "delete" => e.targets \subseteq e.snapshot /\ Cardinality(e.targets)=1)
  /\ (e.kind = "auto" => /\ e.targets \subseteq Incoming /\ e.opened = e.c
                         /\ e.trigger \in e.past /\ e.targets = log[e.trigger].targets)
StepSafety == [][/\ \A r \in R,c \in C :
                       /\ Deleted(have[r],log,c) \subseteq Deleted(have'[r],log',c)
                       /\ Acked(have[r],log,c) \subseteq Acked(have'[r],log',c)
                       /\ (<<r,c>> \notin scope' => Obs(have[r],log,c)=Obs(have'[r],log',c))]_vars
EventuallyIncorporated == \A d \in Dots : (d \in Used) ~> (\A r \in R : d \in have[r])
Healed == <>stable
\* Negative controls: intentionally false comparison claim / omitted fairness.
IncorrectDeliveryImpliesIncorporation == \A r \in R : ready[r] \subseteq have[r]
UnfairSpec == Init /\ [][Next]_vars
ScenarioOutcome == Mode # "script" \/ ~Done \/
  CASE test = 1 -> active[1]=2 /\ Unread(have[1],log,2)=0
    [] test = 2 -> active[1]=0 /\ Unread(have[1],log,1)=1
    [] test = 3 -> Visible(have[2],log,1)={}
    [] test = 4 -> Reminder(have[3],log,1)
    [] test = 5 -> ~Reminder(have[3],log,1)
    [] test = 6 -> 1 \notin Visible(have[1],log,1)
    [] test = 7 -> Visible(have[2],log,1)={}
    [] test = 8 -> /\ 1 \in Visible(have[1],log,1) /\ 4 \notin Visible(have[1],log,1)
                  /\ Unread(have[1],log,1)=1
    [] test = 9 -> (\A r \in R : have[r] = Used) =>
                    \A r \in R : Visible(have[r],log,1)={} /\ Unread(have[r],log,2)=1
=============================================================================
