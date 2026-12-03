------------------------ MODULE AuditCoalesceSeeded ------------------------
EXTENDS AuditCoalesce
SeedOrigin == CHOOSE r \in R : TRUE
SeedFact == CHOOSE f \in F : TRUE
SeedEnd == [Zero EXCEPT ![SeedOrigin]=1]
SeedInit ==
 /\ events = <<[o |-> SeedOrigin,n |-> 1,base |-> Zero,
                 ending |-> SeedEnd,full |-> {SeedFact},delta |-> {SeedFact}]>>
 /\ v=[r \in R |-> SeedEnd] /\ facts=[r \in R |-> {SeedFact}]
 /\ journal=[r \in R |-> {}] /\ pulse=FALSE
 /\ plan=[on |-> FALSE,src |-> CHOOSE r \in R:TRUE,dst |-> CHOOSE r \in R:TRUE,
      base |-> Zero,work |-> Zero,goal |-> Zero,source |-> {},fields |-> {},todo |-> {}]
SeedSpec == SeedInit /\ [][Next]_vars /\ WF_vars(Extend) /\ WF_vars(Finish)
NoCoalescedEntry == \A r \in R : \A p \in journal[r] :
                   \A o \in R : p.ending[o]-p.base[o]<=1
=============================================================================
