"""Derive an audit-only patch-cache refinement from the copied candidate model."""
from pathlib import Path
root = Path(__file__).resolve().parent / 'models'
source = (root / 'PatchTransfer.tla').read_text(encoding='utf-8')
source = source.replace('MODULE PatchTransfer', 'MODULE AuditCoalesce')
source = source.replace('Eligible(i) ==', 'Eligible(i) ==')
source = source.replace('events[i].base', 'i.base')
source = source.replace('events[i].ending', 'i.ending')
source = source.replace('events[i].delta', 'i.delta')
# CompletePrefixes refers to the immutable original-event oracle, not journal rows.
source = source.replace('Cover(v[r],i.base)', 'Cover(v[r],events[i].base)')
source = source.replace('@\\cup{Len(events)+1}',
                        '@\\cup{[base |-> e.base, ending |-> e.ending, delta |-> e.delta]}')
source = source.replace('\\E s,d \\in R,i \\in Ids,p \\in SUBSET F : Entry(s,d,i,p)',
                        '\\E s,d \\in R : \\E i \\in journal[s],p \\in SUBSET F : Entry(s,d,i,p)')
addition = r'''
Coalesce(r,p,q) ==
 /\ p \in journal[r] /\ q \in journal[r] /\ p # q
 /\ p.ending = q.base
 /\ (Fault="CoalesceNonempty" \/ (p.delta={} /\ q.delta={}))
 /\ journal'=[journal EXCEPT ![r]=(@\{p,q})\cup
                  {[base |-> p.base,ending |-> q.ending,delta |-> {}]}]
 /\ UNCHANGED <<events,v,facts,plan,pulse>>
'''
source = source.replace('Next ==', addition + '\nNext ==')
source = source.replace('\\/ Extend \\/ Finish \\/ Noise',
                        '\\/ Extend \\/ Finish \\/ Noise\n'
                        '        \\/ \\E r \\in R : \\E p,q \\in journal[r] : Coalesce(r,p,q)')
(root / 'AuditCoalesce.tla').write_text(source, encoding='utf-8')
config = (root / 'PatchTransfer.cfg').read_text(encoding='utf-8')
(root / 'AuditCoalesce.cfg').write_text(config, encoding='utf-8')
(root / 'AuditCoalesceFault.cfg').write_text(
    config.replace('Fault = "None"', 'Fault = "CoalesceNonempty"'), encoding='utf-8')
print('Created AuditCoalesce model and positive/negative configurations.')
