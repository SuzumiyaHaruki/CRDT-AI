"""Render measurement tables from raw recorded results, with no invented values."""
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent
def delta(row,mode,field,phase='initial'):
    return row['final'][mode][field]-row[phase][mode][field]
def main():
    result=json.loads((HERE/'raw'/'costs_v3.json').read_text(encoding='utf-8'))
    lines=['# Executed Cost Experiments','',
      'Serialized-cost simulation of identical valid histories; bytes include the explicitly specified packet model. These are not deployed network or throughput measurements. A = frozen snapshots; B = explicit arrays; C0 = original delta design; C1 = reminder/certificate optimizations; C2 = reviewed design with safe earlier payload release; C3 = final eager local-clear index reset. Separate C2/C3 source instances must generate equal semantic-history digests.','',
      '| Workload | M | Extra calls | A total bytes | B total bytes | C0 total bytes | C1 total bytes | C2 total bytes | C3 total bytes | C3 record bytes | C3 metadata/protocol bytes |',
      '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for row in result['workloads']:
        f=row['final'];label=row['workload']+('/batch'+str(row['batch']) if row['workload']=='growth' else '')
        lines.append(f"| {label} | {row['messages']} | {row['extra_calls']} | "+' | '.join(f"{f[m]['wire_bytes']:,}" for m in ['A','B','C0','C1','C2','C3'])+f" | {f['C3']['record_bytes']:,} | {f['C3']['metadata_and_protocol_bytes']:,} |")
    lines+=['','## Incremental phases','','| Workload | M | A phase bytes | B phase bytes | C0 phase bytes | C2 phase bytes | C0 certificates in phase | C2 certificates in phase |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for row in result['workloads']:
        if not row['extra_calls']:continue
        lines.append(f"| {row['workload']} | {row['messages']} | "+' | '.join(f"{delta(row,m,'wire_bytes'):,}" for m in ['A','B','C0','C2'])+f" | {delta(row,'C0','certificates_emitted'):,} | {delta(row,'C2','certificates_emitted'):,} |")
    lines+=['','## Disconnection and reconnection','','| Workload | Candidate | Reconnect wire bytes | Pending source header bytes before reconnect | Deleted record bytes retained | Source target-node bytes | All peers cached target-node bytes |','|---|---|---:|---:|---:|---:|---:|']
    for row in result['workloads']:
        if row['before_reconnect'] is None:continue
        for m in ['A','B','C0','C1','C2','C3']:
            p=row['before_reconnect'][m]
            lines.append(f"| {row['workload']} | {m} | {delta(row,m,'wire_bytes','before_reconnect'):,} | {p['pending_header_bytes']:,} | {p['retained_deleted_record_bytes']:,} | {p['source_target_bytes']:,} | {p['peer_target_bytes']:,} |")
    lines+=['','## Causal-context encoding probe','','An isolated encoding comparison, not an enabled protocol change. Own-origin context can be reconstructed from dot n-1 in the sparse candidate.','','| N | Context | Dense bytes | Sparse bytes | Adaptive tag plus smaller representation |','|---:|---|---:|---:|---:|']
    for row in result['context_alternatives']:
        lines.append(f"| {row['N']} | {row['pattern']} | {row['dense_bytes']} | {row['sparse_bytes_with_implicit_own']} | {row['adaptive_tag_plus_min_bytes']} |")
    lines+=['','## Local clear target-node allocation','','These are cumulative newly allocated immutable target nodes, not retained bytes, RSS, or operation timings. History/data facts and original targets are still processed.','','| Workload | M | C2 clear allocations | C3 clear allocations | Equal semantic history |','|---|---:|---:|---:|---|']
    for row in result['workloads']:
        if 'clear' not in row['workload'] and row['workload']!='delete_offline':continue
        lines.append(f"| {row['workload']} | {row['messages']} | {row['final']['C2']['source_clear_target_nodes_allocated']:,} | {row['final']['C3']['source_clear_target_nodes_allocated']:,} | {row['C2_C3_same_semantic_history']} |")
    query_file=HERE/'raw'/'queries_v3.json'
    if query_file.exists():
        query=json.loads(query_file.read_text(encoding='utf-8'))
        lines+=['','## Reminder query microbenchmarks','','Medians of five samples after warm-up. Raw nanosecond samples and environment are preserved. No recorded TLC run was active.','','| N | K | Reminder state | Baseline median ms | Cached median ms | Baseline/cached ratio |','|---:|---:|---|---:|---:|---:|']
        for row in query['queries']:
            lines.append(f"| {row['N']} | {row['K']} | {row['state']} | {row['baseline']['median_ns']/1e6:.4f} | {row['optimized']['median_ns']/1e6:.4f} | {row['median_ratio']:.2f} |")
        lines+=['','## Reminder mutation trade-off','','Measured kernel work for 1,000 valid set/clear pairs; not complete operation latency.','','| N | Baseline median ms | Cached median ms | Cached/baseline ratio |','|---:|---:|---:|---:|']
        for row in query['mutations']:
            lines.append(f"| {row['N']} | {row['baseline']['median_ns']/1e6:.4f} | {row['optimized']['median_ns']/1e6:.4f} | {row['optimized_to_baseline_ratio']:.2f} |")
    (HERE/'experiment_results.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('\n'.join(lines))
if __name__=='__main__':main()
