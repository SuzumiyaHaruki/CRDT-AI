-------------------------- MODULE Initialization --------------------------
EXTENDS Naturals, FiniteSets, Sequences, TLC
CONSTANTS Budget, PerConversation, PageSize, Fault
M == {1,2,3,4}
C == {1,2}
Conv(m) == IF m\in{1,2} THEN 1 ELSE 2
Size == [m\in M |-> CASE m=1 -> 5 [] m=2 -> 1 [] m=3 -> 2 [] OTHER -> 1]
RECURSIVE Bytes(_), Pick(_,_,_)
Bytes(s) == IF s={} THEN 0 ELSE LET m==CHOOSE x\in s:TRUE IN Size[m]+Bytes(s\{m})
Nth(s,c,k) == IF Cardinality({m\in s:Conv(m)=c})<k THEN 0
 ELSE CHOOSE m\in s : Conv(m)=c /\ Cardinality({n\in s:Conv(n)=c /\ n>m})=k-1
Candidates(s) == [j\in 1..(2*PerConversation) |-> Nth(s,IF j%2=1 THEN 1 ELSE 2,(j+1)\div 2)]
Pick(q,b,s) == IF Len(q)=0 THEN s ELSE
 IF Head(q)=0 THEN Pick(Tail(q),b,s) ELSE
 IF Size[Head(q)]<=b THEN Pick(Tail(q),b-Size[Head(q)],s\cup{Head(q)}) ELSE Pick(Tail(q),b,s)
Select(s) == Pick(Candidates(s),Budget,{})
Window(s,b) == {m\in s:m>b /\ Cardinality({n\in s:n>b /\ n<m})<PageSize}
VARIABLES sk, sd, ck, cd, cache, phase, cut, selected, initPending, initDownloaded,
          pagePending, pageSlots, boundary, reply, replyInitial, good, pulse
vars == <<sk,sd,ck,cd,cache,phase,cut,selected,initPending,initDownloaded,
          pagePending,pageSlots,boundary,reply,replyInitial,good,pulse>>
Init ==
 /\ sk={1,2,3} /\ sd={} /\ ck={4} /\ cd={} /\ cache={4}
 /\ phase="new" /\ cut={} /\ selected={} /\ initPending={} /\ initDownloaded={}
 /\ pagePending={} /\ pageSlots={} /\ boundary=0
 /\ reply={} /\ replyInitial=FALSE /\ good=TRUE /\ pulse=FALSE
Capture ==
 /\ phase="new"
 /\ ck'=ck\cup sk /\ cd'=cd\cup sd /\ cut'=sk\sd
 /\ selected'=Select(sk\sd) /\ initPending'=Select(sk\sd)\cache
 /\ phase'="loading"
 /\ UNCHANGED <<sk,sd,cache,initDownloaded,pagePending,pageSlots,boundary,reply,replyInitial,good,pulse>>
Sync ==
 /\ phase#"new" /\ ck'=ck\cup sk /\ cd'=cd\cup sd
 /\ UNCHANGED <<sk,sd,cache,phase,cut,selected,initPending,initDownloaded,
                pagePending,pageSlots,boundary,reply,replyInitial,good,pulse>>
Admit(m) ==
 /\ m\in M\sk /\ sk'=sk\cup{m}
 /\ UNCHANGED <<sd,ck,cd,cache,phase,cut,selected,initPending,initDownloaded,
                pagePending,pageSlots,boundary,reply,replyInitial,good,pulse>>
Delete(m) ==
 /\ m\in sk\sd /\ sd'=sd\cup{m}
 /\ UNCHANGED <<sk,ck,cd,cache,phase,cut,selected,initPending,initDownloaded,
                pagePending,pageSlots,boundary,reply,replyInitial,good,pulse>>
Respond ==
 /\ phase#"new" /\ reply={}
 /\ reply'=(initPending\cup pagePending)\cap(sk\sd)
 /\ replyInitial'=(phase="loading")
 /\ UNCHANGED <<sk,sd,ck,cd,cache,phase,cut,selected,initPending,initDownloaded,
                pagePending,pageSlots,boundary,good,pulse>>
Resolve ==
 LET wanted==initPending\cup pagePending
     returned==IF Fault="LateBody" THEN reply\cap wanted ELSE (reply\cap wanted)\cd
 IN
 /\ phase#"new" /\ ((reply\cap wanted)#{} \/ (cd\cap wanted)#{})
 /\ cache'=cache\cup returned
 /\ initPending'=initPending\(reply\cup cd)
 /\ pagePending'=pagePending\(reply\cup cd)
 /\ initDownloaded'=initDownloaded\cup(IF replyInitial THEN reply\cap selected ELSE {})
 /\ reply'={}
 /\ good'=(good /\ returned\subseteq(ck\cd))
 /\ UNCHANGED <<sk,sd,ck,cd,phase,cut,selected,pageSlots,boundary,replyInitial,pulse>>
FinishInit ==
 /\ phase="loading" /\ initPending={} /\ phase'="ready"
 /\ UNCHANGED <<sk,sd,ck,cd,cache,cut,selected,initPending,initDownloaded,
                pagePending,pageSlots,boundary,reply,replyInitial,good,pulse>>
Page(b,c) ==
 LET w==Window({m\in ck\cd:Conv(m)=c},b)
 IN
 /\ phase="ready" /\ pagePending={}
 /\ boundary'=b /\ pageSlots'=w /\ pagePending'=w\cache
 /\ good'=(good /\ w\subseteq(ck\cd) /\ Cardinality(w)<=PageSize)
 /\ UNCHANGED <<sk,sd,ck,cd,cache,phase,cut,selected,initPending,
                initDownloaded,reply,replyInitial,pulse>>
Evict(m) ==
 /\ m\in cache\{4} /\ cache'=cache\{m}
 /\ UNCHANGED <<sk,sd,ck,cd,phase,cut,selected,initPending,initDownloaded,
                pagePending,pageSlots,boundary,reply,replyInitial,good,pulse>>
Noise ==
 /\ pulse'=~pulse
 /\ UNCHANGED <<sk,sd,ck,cd,cache,phase,cut,selected,initPending,initDownloaded,
                pagePending,pageSlots,boundary,reply,replyInitial,good>>
Next == Capture \/ Sync \/ Respond \/ Resolve \/ FinishInit \/ Noise
        \/ (\E m\in M:Admit(m) \/ Delete(m) \/ Evict(m))
        \/ (\E b\in M\cup{0},c\in C:Page(b,c))
Spec == Init /\ [][Next]_vars /\ WF_vars(Capture) /\ WF_vars(Sync)
        /\ WF_vars(Respond) /\ WF_vars(Resolve) /\ WF_vars(FinishInit)
Safety == /\ good /\ 4\in ck
          /\ selected=Select(cut) /\ Bytes(selected)<=Budget
          /\ \A c\in C:Cardinality({m\in selected:Conv(m)=c})<=PerConversation
          /\ initDownloaded\subseteq selected /\ Bytes(initDownloaded)<=Budget
          /\ (phase="ready" => initPending={})
Initialized == <> (phase="ready")
PagesFinish == (pagePending#{}) ~> (pagePending={})
=============================================================================
