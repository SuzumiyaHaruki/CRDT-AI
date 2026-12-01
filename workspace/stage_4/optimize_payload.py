"""Add source-local all-admitted evidence and safe earlier deleted-payload release."""
from pathlib import Path
HERE=Path(__file__).resolve().parent;S2=HERE.parent/'stage_2';S3=HERE.parent/'stage_3'
def rep(t,a,b):
    assert a in t,a[:140]
    return t.replace(a,b)
def main():
    p=S2/'pseudocode.md';t=p.read_text(encoding='utf-8')
    t=rep(t,'    # Keep accepted header, ack, and complete Payload until safe cleanup.',
              '    ReleaseDeletedPayloadIfSafe(m)\n    # Keep accepted header and ack/deleted/storage-evidence facts permanently.')
    t=rep(t,'''    Messages[m].globallyDeleted = true
    Payload.removeIfPresent(m)
    StagedRecord.removeIfPresent(m)
    # Cancel unneeded record fetches outside this transaction after commit.''', '''    Messages[m].globallyDeleted = true
    Messages[m].allAccepted = true       # all applied deletions imply all accepted m
    ReleaseDeletedPayloadIfSafe(m)

CanOmitDeletedPayload(m):
    return m in Messages and Messages[m].deleted and (
        Messages[m].allAccepted or Messages[m].globallyDeleted)

ReleaseDeletedPayloadIfSafe(m):          # only inside ATOMIC
    if CanOmitDeletedPayload(m):
        Payload.removeIfPresent(m)
        StagedRecord.removeIfPresent(m)
        ReleaseEncodedMessageOwnership(m)
    # Query/packet pins may finish; cancel obsolete local fetches after commit.

MarkAllAccepted(m):                     # only after all-peer APPLIED for own ADMIT
    assert m in Messages
    Messages[m].allAccepted = true
    ReleaseDeletedPayloadIfSafe(m)''')
    t=rep(t,'(header, ack=false, deleted=false, globallyDeleted=false)',
              '(header, ack=false, deleted=false, globallyDeleted=false, allAccepted=false)')
    t=rep(t,'if m not in Messages or not Messages[m].globallyDeleted:', 'if not CanOmitDeletedPayload(m):')
    t=rep(t,'            e = Outbox[n]\n            if e.kind in {DELETE_ONE, DELETE_ALL}',
              '            e = Outbox[n]\n            if e.kind == ADMIT:\n                MarkAllAccepted(e.argument.id)\n            if e.kind in {DELETE_ONE, DELETE_ALL}')
    t=rep(t,'unless local globallyDeleted already makes them unnecessary.', 'unless CanOmitDeletedPayload(m) already makes them unnecessary.')
    t=rep(t,'unless already retained or globallyDeleted.', 'unless already retained or CanOmitDeletedPayload(m).')
    t=rep(t,'Only obsolete requests or globally deleted records can lack needed bytes.',
              'Only obsolete requests or safely omitted locally deleted records can lack bytes.')
    t=rep(t,'A live target/header or non-deleted admission missing bytes is a bug.',
              'A live target/header, or a still-needed record without safe omission evidence, missing bytes is a bug.')
    t=rep(t,'A GC memo remains valid after a duplicate external acceptance because globallyDeleted suppresses retaining that duplicate\'s payload.',
              'A GC memo remains valid after a duplicate external acceptance because permanent local deletion plus storage-safety evidence suppresses retaining that duplicate\'s payload.')
    t=rep(t,'record omission is restricted to the certificate-safe case.',
              'record omission requires local deletion plus all-admitted evidence or a globally stable deletion certificate.')
    t=rep(t,'after every member incorporated its delete.', 'after every member incorporated its delete.')
    t += '''
## 11. Earlier release after globally confirmed admission

allAccepted is local monotone storage evidence, not a replicated business update or an assumption about external retention. MarkAllAccepted is executed only when AdvanceStable retires this source's own ADMIT after all fixed peers sent APPLIED for that dot. The source already accepted it locally, so every member has accepted the ID. The bit is retained after header retirement. A stable deletion certificate is another sufficient proof and sets it as well. It is not inferred merely from one peer, local visibility, a sent packet, or receipt of someone else's ADMIT.

Release still requires local deleted=true. Every other replica known to have accepted m either retains its complete record while visible, or has permanent deletion and can incorporate a duplicate without bytes. Consequently a deleted source can stop serving m even before other replicas incorporate its deletion; any now-unanswerable old GET is already unnecessary at its destination. This does not release a still-visible local record or a deleted record whose initial admission remains unknown at some member. Keep message identity/flags, allAccepted, V and source update/target responsibilities. No additional network packet or counter is introduced.

ReleaseEncodedMessageOwnership drops the canonical MESSAGE blob's storage owner along with Payload/StagedRecord ownership, while preserving existing transient pins. This is the same ownership contract used by certificate cleanup. New external duplicates of a safely omitted deleted ID retain the immutable header and fresh logical dot but need not store content again. Other sources that lack allAccepted evidence continue retaining deleted bytes until their own admission becomes globally confirmed or a deletion certificate arrives.
'''
    p.write_text(t,encoding='utf-8')
    p=S2/'algorithm_specification.md';t=p.read_text(encoding='utf-8')
    t=rep(t,'ack, deleted, globallyDeleted;', 'ack, deleted, globallyDeleted, allAccepted;')
    t=rep(t,'globallyDeleted is storage evidence, not a new deletion effect.',
              'globallyDeleted and allAccepted are storage evidence, not new business effects. allAccepted records proof that every fixed member has accepted this ID.')
    t=rep(t,'store complete record unless globallyDeleted already permits omission;',
              'store complete record unless local deletion and allAccepted or globallyDeleted evidence permit omission;')
    t=rep(t,'Payload removal is a separate rule in Section 9.', 'Payload removal follows the storage-evidence rules in Section 9, also checked when a local deletion becomes effective.')
    t=rep(t,'The source stores complete records until the Section 9 rule makes omission safe.',
              'The source stores complete records until the Section 9 rule makes omission safe. A source may omit a locally deleted record after every member has accepted that ID, even before deletion is globally applied; a destination then already has its complete record or permanent deletion.')
    needle='### 9.2 Deleted-payload certificates'
    t=rep(t,needle,'''When retiring an own-origin ADMIT, set Messages[m].allAccepted=true after all-member APPLIED evidence, before forgetting its header. This evidence remains local and monotone. If m is already locally deleted, release its payload and encoded bytes; otherwise retain its visible record. When m later becomes deleted, the same test permits immediate release. An admission receipt at only some peers is insufficient.

The safety lemma is per destination: known prior acceptance plus permanent state retention means either m is still visible with a complete record, or it is deleted and needs no payload. Thus allAccepted plus local deletion suffices to stop serving this source's copy. A never-globally-admitted deleted record remains retained, preventing the initial-delivery counterexample. Source headers and exact targets still obey the all-member retirement rule; this optimization removes no logical update.

'''+needle)
    t=rep(t,'For every target, set globallyDeleted=true and remove its complete payload if present.',
              'For every target, set globallyDeleted=true and allAccepted=true, and remove its complete payload if present.')
    t=rep(t,'deleted bytes B_dead awaiting a safe certificate;',
              'deleted bytes B_dead lacking allAccepted or stable-deletion evidence;')
    t=rep(t,'complete records until the Section 9 rule', 'complete records until the Section 9 rule')
    t=rep(t,'and no long-lived completed-GC root cache.',
              'no long-lived completed-GC root cache, and earlier locally deleted-payload release after confirmed all-member admission.')
    p.write_text(t,encoding='utf-8')
    p=S2/'candidate_designs.md';t=p.read_text(encoding='utf-8')
    t=rep(t,'The final C variant caches exact reminder survival counts, omits empty deletion certificates and does not keep completed GC roots solely for reuse.',
              'The final C variant caches exact reminder survival counts, omits empty deletion certificates, does not keep completed GC roots solely for reuse, and releases locally deleted records after existing receipts prove every member has accepted them.')
    t=rep(t,'The two selected optimization groups are derived reminder-query caching and certificate/GC-cache overhead reduction.',
              'The selected optimizations are derived reminder-query caching, certificate/GC-cache overhead reduction, and earlier locally deleted-payload release using confirmed admission receipts.')
    t=rep(t,'Quantitative measurements and executable correctness checks remain later-stage obligations; the paper cost bounds and design arguments here are not benchmark or model-checking evidence.',
              'At the initial Stage 2 handoff, quantitative measurements and executable checks were later-stage obligations. They are now supplied in D-05–D-10; the original paper comparisons alone are not benchmark or model-checking evidence.')
    t += '\nThe tables above describe the original candidate-selection baseline. The final local allAccepted storage bit improves its deleted-payload row when this source already confirmed an admission everywhere; it remains conservative while some replica has never accepted the message. D-08 separates the original C0, intermediate C1 and final C2 measurements.\n'
    p.write_text(t,encoding='utf-8')
    p=S3/'ChatHistory.tla';t=p.read_text(encoding='utf-8')
    t=rep(t,'/\\ m \\in st[r].p /\\ \\A q \\in R : m \\in st[q].d',
              '/\\ m \\in st[r].p /\\ m \\in st[r].d /\\ \\A q \\in R : m \\in st[q].a')
    p.write_text(t,encoding='utf-8')
    p=S3/'Retention.tla';t=p.read_text(encoding='utf-8')
    # Add a ghost set only to witness evidence used by early local release.
    t=rep(t,'cert,certSeen,again','cert,certSeen,again,acceptedEvidence')
    t=rep(t,'/\\ cert=FALSE /\\ certSeen={} /\\ again={}',
              '/\\ cert=FALSE /\\ certSeen={} /\\ again={} /\\ acceptedEvidence={}')
    # Existing UNCHANGED lists not all end in exactly the first string above.
    lines=t.splitlines()
    for i,line in enumerate(lines):
        if 'UNCHANGED <<' in line and 'acceptedEvidence' not in line:
            lines[i]=line.replace('>>',',acceptedEvidence>>')
    t='\n'.join(lines)+'\n'
    insertion='''EarlyRelease(r) ==
  /\\ r \\in {1,2} /\\ r \\in d /\\ r \\in p
  /\\ ((r=1 /\\ created1>=1 /\\ (\\A q \\in R \\ {1} : ack1[q]>=1)) \\/
       (r=2 /\\ created2 /\\ (\\A q \\in R \\ {2} : ack2[q]=1)) \\/ Fault="earlyAccepted")
  /\\ p'=p \\ {r} /\\ safe'=safe \\cup {r} /\\ acceptedEvidence'=acceptedEvidence \\cup {r}
  /\\ UNCHANGED <<a,d,everD,v1,v2,created1,created2,ack1,ack2,out1,out2,cert,certSeen,again>>
'''
    t=rep(t,'Next == AdmitOriginal',insertion+'Next == AdmitOriginal')
    t=rep(t,'ApplyCertificate(r) \\/ ExternalAgain(r) \\/ Forget(r)', 'ApplyCertificate(r) \\/ ExternalAgain(r) \\/ Forget(r) \\/ EarlyRelease(r)')
    t=rep(t,'WF_vars(ApplyDuplicate(r)) /\\ WF_vars(Receipt2(r)) /\\ WF_vars(ApplyCertificate(r)))',
              'WF_vars(ApplyDuplicate(r)) /\\ WF_vars(Receipt2(r)) /\\ WF_vars(ApplyCertificate(r)) /\\ WF_vars(EarlyRelease(r)))')
    t=rep(t,'Progress ==', 'AcceptedEvidenceTruth == acceptedEvidence#{} => a=R\nNoEarlyWitness == ~(acceptedEvidence#{} /\\ d#R)\nProgress ==')
    p.write_text(t,encoding='utf-8')
    for name in ['Retention','retention_early_gc','retention_forget']:
        p=S3/(name+'.cfg');t=p.read_text(encoding='utf-8')
        t=rep(t,'SafeOmission','SafeOmission AcceptedEvidenceTruth');p.write_text(t,encoding='utf-8')
    t=(S3/'Retention.cfg').read_text(encoding='utf-8')
    (S3/'negative_early_accepted.cfg').write_text(t.replace('Fault = "none"','Fault = "earlyAccepted"'),encoding='utf-8')
    (S3/'witness_early_payload.cfg').write_text(t+'INVARIANT NoEarlyWitness\n',encoding='utf-8')
    print('Added safe locally deleted-payload release after all-member admission evidence.')
if __name__=='__main__':main()
