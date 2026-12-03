---------------------------- MODULE AuditLifecycle ----------------------------
EXTENDS Scenarios

AuditScript == <<
 L("add",A,1,{1}), L("add",D,1,{2}), L("add",A,2,{3}),
 X("merge",A,B), X("merge",D,B), L("fetch",B,0,{1,2}),
 X("body",A,B), L("open",B,1,{}), L("availability",B,0,{}),
 L("clear",B,1,{}), L("set",B,2,{}), L("gc",A,0,{}),
 L("add",D,2,{4}), X("report",A,B), L("availability",B,0,{}),
 X("report",A,B), X("merge",B,D), L("gc",D,0,{}),
 L("open",B,2,{}), X("merge",D,B), L("finish",B,0,{}),
 X("merge",B,A), L("gc",A,0,{}) >>

AuditStep == /\ pc < Len(AuditScript)
             /\ Do(AuditScript[pc+1])
             /\ pc' = pc+1
AuditSpec == SInit /\ [][AuditStep]_allvars /\ WF_allvars(AuditStep)
AuditFinished == <> (pc=Len(AuditScript))
AuditSafety == StateOK
 /\ (pc=7 => requested[B]={1,2} /\ bodies[B]={1} /\ cache[B]={})
 /\ (pc=10 => active[B]=1 /\ dl[B]={1,2} /\ requested[B]={1,2})
 /\ (pc=Len(AuditScript) =>
       requested[B]={} /\ cache[B]={} /\ Hist(B,1)={}
       /\ Hist(B,2)={3,4} /\ Unread(B,2)={}
       /\ active[B]=2 /\ Flag(B,2)
       /\ pins[A]={3} /\ pins[D]={4})
=============================================================================
