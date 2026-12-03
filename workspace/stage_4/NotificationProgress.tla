------------------------- MODULE NotificationProgress -------------------------
EXTENDS Naturals, TLC
CONSTANT Fault
VARIABLES notified, incorporated, deleted, pending, pulse
vars == <<notified,incorporated,deleted,pending,pulse>>
Init == /\ notified=FALSE /\ incorporated=FALSE /\ deleted={}
        /\ pending=TRUE /\ pulse=FALSE
Notify == /\ ~notified /\ notified'=TRUE
          /\ deleted'=(IF Fault="TrustNotice" THEN {1} ELSE deleted)
          /\ UNCHANGED <<incorporated,pending,pulse>>
Sync == /\ ~incorporated /\ Fault#"NoSync"
        /\ incorporated'=TRUE /\ deleted'={1,2}
        /\ UNCHANGED <<notified,pending,pulse>>
Resolve == /\ pending /\ 1\in deleted /\ pending'=FALSE
           /\ UNCHANGED <<notified,incorporated,deleted,pulse>>
Noise == /\ pulse'=~pulse /\ UNCHANGED <<notified,incorporated,deleted,pending>>
Next == Notify \/ Sync \/ Resolve \/ Noise
Spec == Init /\ [][Next]_vars /\ WF_vars(Sync) /\ WF_vars(Resolve)
Safety == deleted=(IF incorporated THEN {1,2} ELSE {}) /\ (~pending => incorporated)
Progress == <>~pending
=============================================================================
