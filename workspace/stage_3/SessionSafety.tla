--------------------------- MODULE SessionSafety ---------------------------
EXTENDS Integers, FiniteSets, TLC
CONSTANT Fault
Q == {1,2}
I == {1,2}
VARIABLES issued, cur, high, server, source, birth, requests, packets,
          controls, closed, got, applied, up, reportC, reportS, valid
vars == <<issued,cur,high,server,source,birth,requests,packets,controls,
          closed,got,applied,up,reportC,reportS,valid>>
Init == /\ issued=0 /\ cur=0 /\ high=0 /\ server=0 /\ source={1}
        /\ birth=[q \in Q |-> {}] /\ requests={} /\ packets={}
        /\ controls={} /\ closed={} /\ got=[i \in I |-> -1]
        /\ applied={} /\ up=TRUE /\ reportC=TRUE /\ reportS=TRUE /\ valid=TRUE
Start ==
 /\ cur=0 /\ issued<2 /\ up /\ reportC
 /\ issued'=issued+1 /\ cur'=issued+1 /\ requests'=requests\cup{issued+1}
 /\ got'=[i \in I |-> -1]
 /\ UNCHANGED <<high,server,source,birth,packets,controls,closed,applied,reportC,reportS,up,valid>>
Serve(q) ==
 /\ q \in requests /\ q>high
 /\ high'=q
 /\ server'=(IF reportS THEN q ELSE 0)
 /\ birth'=(IF reportS THEN [birth EXCEPT ![q]=source] ELSE birth)
 /\ closed'=(IF reportS THEN closed ELSE closed\cup{q})
 /\ UNCHANGED <<issued,cur,source,requests,packets,controls,got,applied,up,reportC,reportS,valid>>
Reject(q) ==
 /\ q \in requests /\ q<=high /\ q#server
 /\ closed'=closed\cup{q}
 /\ UNCHANGED <<issued,cur,high,server,source,birth,requests,packets,controls,
                got,applied,up,reportC,reportS,valid>>
Emit(i) ==
 /\ server#0 /\ i \in I
 /\ packets'=packets\cup{[q |-> server,i |-> i,val |-> IF i\in birth[server] THEN 1 ELSE 0]}
 /\ UNCHANGED <<issued,cur,high,server,source,birth,requests,controls,
                closed,got,applied,up,reportC,reportS,valid>>
Receive(p) ==
 /\ p \in packets /\ up /\ cur#0
 /\ (p.q=cur \/ Fault="StaleApply")
 /\ got'=[got EXCEPT ![p.i]=p.val]
 /\ UNCHANGED <<issued,cur,high,server,source,birth,requests,packets,controls,
                closed,applied,up,reportC,reportS,valid>>
Publish ==
 /\ cur#0 /\ \A i \in I : got[i]#-1
 /\ valid'=(valid /\ ({i \in I:got[i]=1}=birth[cur]) /\ cur\notin applied)
 /\ applied'=applied\cup{cur} /\ controls'=controls\cup{cur} /\ cur'=0
 /\ UNCHANGED <<issued,high,server,source,birth,requests,packets,closed,got,up,reportC,reportS>>
Cancel ==
 /\ cur#0
 /\ controls'=controls\cup{cur} /\ cur'=0 /\ got'=[i \in I |-> -1]
 /\ UNCHANGED <<issued,high,server,source,birth,requests,packets,closed,applied,up,reportC,reportS,valid>>
ClosedReply(q) ==
 /\ q \in closed /\ cur=q
 /\ cur'=0 /\ got'=[i \in I |-> -1]
 /\ UNCHANGED <<issued,high,server,source,birth,requests,packets,controls,
                closed,applied,up,reportC,reportS,valid>>
Receipt(q) ==
 /\ q \in controls /\ server=q /\ server'=0
 /\ UNCHANGED <<issued,cur,high,source,birth,requests,packets,controls,
                closed,got,applied,up,reportC,reportS,valid>>
OfflineCleanup ==
 /\ ~reportS /\ server#0 /\ server'=0
 /\ UNCHANGED <<issued,cur,high,source,birth,requests,packets,controls,
                closed,got,applied,up,reportC,reportS,valid>>
Environment ==
 /\ \E a,b,c \in BOOLEAN : up'=a /\ reportC'=b /\ reportS'=c
 /\ UNCHANGED <<issued,cur,high,server,source,birth,requests,packets,controls,closed,got,applied,valid>>
Update ==
 /\ source={1} /\ source'={1,2}
 /\ UNCHANGED <<issued,cur,high,server,birth,requests,packets,controls,closed,got,applied,up,reportC,reportS,valid>>
Next == Start \/ Publish \/ Cancel \/ OfflineCleanup \/ Environment \/ Update
        \/ (\E q \in Q : Serve(q) \/ Reject(q) \/ Receipt(q) \/ ClosedReply(q))
        \/ (\E i \in I : Emit(i)) \/ (\E p \in packets : Receive(p))
Spec == Init /\ [][Next]_vars
Safety == valid /\ high<=issued /\ (cur#0 => cur=issued)
          /\ (server#0 => server=high) /\ applied\subseteq Q
=============================================================================
