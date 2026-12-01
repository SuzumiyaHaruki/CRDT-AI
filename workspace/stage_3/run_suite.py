"""Run the documented suites sequentially, preserving individual raw evidence."""
from pathlib import Path
import json, subprocess, sys
HERE = Path(__file__).resolve().parent
groups = {
 "audit_clear": [("ClearRefinement","ClearRefinement","pass")] +
                [("ClearRefinement",n,"counterexample") for n in
                 ["negative_clear_remote","negative_clear_facts","negative_clear_pin","witness_clear_late"]],
 "optimization": [("EmptyCertificates","EmptyCertificates","pass"),
                  ("TargetGraph","target_ephemeral","pass"),
                  ("ChatHistory","negative_reminder_cache","counterexample"),
                  ("EmptyCertificates","negative_certificate_gap","counterexample"),
                  ("EmptyCertificates","witness_empty_certificate","counterexample"),
                  ("Retention","negative_early_accepted","counterexample"),
                  ("Retention","witness_early_payload","counterexample")],
 "more": [("ChatHistory","core_both_conversations","pass"),("Sequential","sequential","pass")] + [("VerificationCoverage","coverage_"+g,"counterexample") for g in ["threeOrigins","ackDelete","duplicateDelete","cleanup","afterReconnect","crossCausalBuffer"]],
 "scenarios": [("ScenarioRegression",n,"pass") for n in ["scenario_open7","scenario_close7","scenario_clear","scenario_reminder"]],
 "core": [("ChatHistory",n,"pass") for n in ["ChatHistory","core_2rep","core_3rep","core_partition","core_bulk","core_late","core_admit3","core_reminder","core_reminder_reset"]],
 "liveness": [("CoreLiveness",n,"pass") for n in ["CoreLiveness","CoreLiveness_auto"]],
 "focused": [(m,m,"pass") for m in ["Transfer","Retention","TargetGraph"]],
 "negative": [("ChatHistory",n,"counterexample") for n in ["negative_no_auto","negative_duplicate_count","negative_retarget","negative_partial","negative_resurrection","negative_reminder","negative_causal"]] +
             [("Transfer","transfer_no_retry","counterexample"),("Transfer","transfer_early_retire","counterexample"),
              ("Retention","retention_early_gc","counterexample"),("Retention","retention_forget","counterexample"),
              ("TargetGraph","target_no_pin","counterexample"),("TargetGraph","target_bad_memo","counterexample")],
 "witness": [("ChatHistory","witness_"+n,"counterexample") for n in ["switch","autoLocal","autoSync","duplicateAdmission","concurrentSettings","twoConversations","close","delete","clearReminder","bulk","offline","reordering","duplicateDelivery","lateClosed"]] + [("TargetGraph","target_witness","counterexample")]
}
def main():
    group=sys.argv[1]
    revision=sys.argv[2] if len(sys.argv)>2 else "v2"
    failed=[]
    (HERE/"raw").mkdir(exist_ok=True)
    for model,config,expected in groups[group]:
        name=config+"_"+revision
        base=name
        repeat=1
        while (HERE/"raw"/(name+".command.json")).exists():
            name=base+"_repeat"+str(repeat)
            repeat+=1
        command=[sys.executable,str(HERE/"run_tlc.py"),model+".tla",config+".cfg","--name",name,"--expected",expected]
        with (HERE/"raw"/(name+".launcher.out")).open("w",encoding="utf-8") as output:
            result=subprocess.run(command,cwd=HERE,stdout=output,stderr=subprocess.STDOUT)
        resultfile=HERE/"raw"/(name+".result.json")
        details=json.loads(resultfile.read_text(encoding="utf-8")) if resultfile.exists() else {}
        print(json.dumps({"name":name,"returncode":result.returncode,"result":details.get("result"),"states":details.get("distinct_states"),"seconds":details.get("seconds"),"violated":details.get("violated_properties")}),flush=True)
        if result.returncode: failed.append(name)
    print(json.dumps({"suite":group,"unexpected_results":failed}),flush=True)
    return bool(failed)
if __name__=="__main__": raise SystemExit(main())
