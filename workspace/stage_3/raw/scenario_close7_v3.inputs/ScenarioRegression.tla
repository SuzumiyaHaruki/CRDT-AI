------------------------- MODULE ScenarioRegression -------------------------
EXTENDS ChatHistory
CONSTANT Case
AllSeen == \A r \in R : Seen(r)=Dots
CaseUser ==
  CASE Case="open7" ->
    CASE users=0 -> Local(1,"Open",1,0)
      [] users=1 -> Local(2,"Admit",1,6)
      [] users=2 -> Local(3,"Admit",1,7)
      [] OTHER -> FALSE
  [] Case="close7" ->
    CASE users=0 -> Local(1,"Open",1,0)
      [] users=1 -> Local(1,"Close",1,0)
      [] users=2 -> Local(2,"Admit",1,6)
      [] users=3 -> Local(3,"Admit",1,7)
      [] OTHER -> FALSE
  [] Case="clearConcurrent" ->
    CASE users=0 -> Local(1,"Clear",1,0)
      [] users=1 -> Local(2,"Admit",1,3)
      [] users=2 -> Local(3,"Set",2,0)
      [] OTHER -> FALSE
  [] Case="reminderReset" ->
    CASE users=0 -> Local(1,"Unset",1,0)
      [] users=1 -> Local(1,"Set",1,0)
      [] users=2 -> Local(2,"Unset",1,0)
      [] users=3 -> AllSeen /\ Local(3,"Unset",1,0)
      [] OTHER -> FALSE
CaseIncorporate(r,d) ==
  /\ ~(Case="reminderReset" /\ users<3 /\ r=2 /\ d[1]=1 /\ d[2]>SeedLen)
  /\ Incorporate(r,d)
CaseNext == CaseUser \/
  (\E r \in R,d \in Dots : Send(r,d) \/ Deliver(r,d) \/ Drop(r,d) \/ Replay(r,d) \/ CaseIncorporate(r,d)) \/
  (\E r \in R,m \in M : Reclaim(r,m))
CaseSpec == Init /\ [][CaseNext]_vars /\ WF_vars(CaseUser) /\
  (\A r \in R,d \in PotentialDots : WF_vars(Send(r,d)) /\ SF_vars(Deliver(r,d)) /\
       WF_vars(CaseIncorporate(r,d)) /\ WF_vars(Replay(r,d)))
Expected ==
  CASE Case="open7" -> \A r \in R : Vis(st[r],1)=M /\ st[r].unread[1]=0
    [] Case="close7" -> \A r \in R : Vis(st[r],1)=M /\ st[r].unread[1]=2
    [] Case="clearConcurrent" -> \A r \in R : Vis(st[r],1)={3} /\ st[r].unread[1]=1 /\ ~Rem(st[r],1) /\ Rem(st[r],2)
    [] Case="reminderReset" -> \A r \in R : ~Rem(st[r],1)
ScenarioSafety ==
  /\ ((users=MaxUser /\ AllSeen) => Expected)
  /\ ((Case="reminderReset" /\ users=3 /\ AllSeen) => (\A r \in R : Rem(st[r],1)))
ScenarioProgress == <>(users=MaxUser /\ AllSeen /\ Expected)
=============================================================================
