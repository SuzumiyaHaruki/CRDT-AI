----------------------------- MODULE Scenarios -----------------------------
EXTENDS ChatHistory
CONSTANTS A, B, D, Case
VARIABLE pc
allvars == <<vars,pc>>
L(k,r,c,t) == [k|->k,r|->r,q|->r,c|->c,t|->t]
X(k,r,q) == [k|->k,r|->r,q|->q,c|->0,t|->{}]
Script == CASE
 Case=1 -> <<L("add",A,1,{1}),L("add",A,1,{2}),L("add",A,2,{3}),
  X("merge",A,B),L("open",B,1,{}),L("clear",B,1,{}),L("add",D,2,{4}),
  X("merge",B,D),X("merge",D,B),L("set",B,1,{}),L("open",B,2,{}),
  X("merge",B,A),X("merge",B,D),L("gc",A,0,{})>>
 [] Case=2 -> <<L("add",A,1,{2}),L("open",A,1,{}),L("close",A,1,{}),
  L("clear",A,1,{}),L("add",B,1,{1}),L("add",D,1,{1}),X("merge",A,B),
  X("merge",B,D),X("merge",D,A),X("merge",D,A),L("gc",A,0,{})>>
 [] Case=3 -> <<L("add",A,1,{1}),L("add",D,2,{4}),X("send",A,D),
  L("add",A,1,{2}),L("open",A,1,{}),L("delete",A,1,{1}),
  X("deliver",A,D),X("inc",A,D),X("drop",A,D),X("merge",A,D),L("gc",A,0,{})>>
 [] Case=4 -> <<L("add",A,1,{1}),L("add",A,1,{2}),X("merge",A,B),
  L("open",B,1,{}),L("availability",B,0,{}),L("clear",B,1,{}),
  L("set",B,2,{}),L("gc",A,0,{}),L("add",A,2,{3}),L("add",D,2,{4}),
  X("report",A,B),L("gc",A,0,{}),L("availability",B,0,{}),X("report",A,B),
  X("merge",B,A),X("merge",D,A),X("merge",A,B),X("merge",A,D)>>
 [] Case=5 -> <<L("add",A,1,{1}),X("merge",A,B),L("fetch",B,0,{1}),
  X("body",A,B),L("open",A,1,{}),L("delete",A,1,{1}),X("merge",A,B),
  L("finish",B,0,{}),L("gc",A,0,{})>>
 [] Case=6 -> <<L("add",A,1,{1}),L("open",B,1,{}),X("merge",A,B),
  L("close",B,1,{}),L("add",A,1,{2}),X("merge",A,B),L("fetch",B,0,{2}),
  X("body",A,B),L("finish",B,0,{}),L("open",B,2,{}),L("add",D,2,{4}),
  X("merge",D,B),L("set",B,1,{}),L("close",B,2,{})>>
 [] Case=7 -> <<L("set",A,1,{}),X("merge",A,B),L("remclear",A,1,{}),
  L("set",A,1,{}),L("remclear",B,1,{}),X("merge",B,D),X("merge",A,D),
  X("merge",D,B),X("merge",D,A),L("remclear",D,1,{}),X("merge",D,A),X("merge",D,B)>>
 [] Case=8 -> <<L("add",A,1,{1}),L("add",A,1,{2}),X("merge",A,B),
  L("clear",A,1,{}),X("send",A,B),X("deliver",A,B),L("add",D,2,{3}),
  X("merge",D,B),X("inc",A,B),X("drop",A,B),X("merge",A,B)>>
Do(x) == CASE
 x.k="merge" -> Direct(x.r,x.q)
 [] x.k="send" -> Send(x.r,x.q)
 [] x.k="deliver" -> \E p\in wire : p.src=x.r /\ p.dst=x.q /\ Deliver(p)
 [] x.k="inc" -> \E p\in mail : p.src=x.r /\ p.dst=x.q /\ Incorporate(p)
 [] x.k="drop" -> \E p\in wire : p.src=x.r /\ p.dst=x.q /\ Drop(p)
 [] x.k="fetch" -> FetchStart(x.r,x.t)
 [] x.k="body" -> FetchReply(x.r,x.q)
 [] x.k="finish" -> FetchFinish(x.r)
 [] x.k="gc" -> Cleanup(x.r)
 [] x.k="availability" -> Availability(x.r)
 [] x.k="report" -> Service(x.r,x.q)
 [] OTHER -> Local(x.r,x.k,x.c,x.t)
SInit == Init /\ pc=0
Step == /\ pc<Len(Script) /\ Do(Script[pc+1]) /\ pc'=pc+1
ScenarioSpec == SInit /\ [][Step]_allvars /\ WF_allvars(Step)
Expected == CASE
 Case=1 -> \A r\in R : Hist(r,1)={} /\ Hist(r,2)={3,4}
                            /\ ak[r]={1,4} /\ Flag(r,1) /\ ~Flag(r,2)
 [] Case=2 -> \A r\in R : Hist(r,1)={1} /\ Unread(r,1)={1} /\ 2\in ak[r]
 [] Case=3 -> ready[D] /\ active[D]=0 /\ kn[D]={1,2,4} /\ dl[D]={1}
                 /\ 4\in pins[D] /\ Unread(D,2)={4}
 [] Case=4 -> active[B]=1 /\ \A r\in R : Hist(r,1)={} /\ Hist(r,2)={3,4}
                                     /\ Flag(r,2) /\ Unread(r,2)={4}
 [] Case=5 -> Hist(B,1)={} /\ cache[B]={} /\ requested[B]={} /\ pins[A]={}
 [] Case=6 -> active[B]=0 /\ Unread(B,1)={2} /\ 2\in cache[B]
                          /\ ak[B]={1,4} /\ Flag(B,1)
 [] Case=7 -> \A r\in R : ~Flag(r,1)
 [] Case=8 -> Hist(B,1)={} /\ Hist(B,2)={3} /\ ak[B]={}
ScenarioSafety == StateOK /\ (pc=Len(Script) => Expected)
 /\ (Case=1 /\ pc=4 => Hist(B,1)={1,2} /\ pins[B]={} /\ cache[B]={})
 /\ (Case=7 /\ pc=7 => Flag(D,1))
 /\ (Case=8 /\ pc=6 => Hist(B,1)={1,2} /\ dl[B]={})
Finished == <> (pc=Len(Script))
NotFinished == pc<Len(Script)
=============================================================================
