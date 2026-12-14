"""Render a private explanation from verified records. No effect on acceptance."""
import json

def render(raw,problem,scores):
    run=json.loads((raw/'run.json').read_bytes())
    pred=json.loads((raw/'predictions.json').read_bytes())
    lines=['# Genesis IV · revision decisions','',scores['run_id'],'',
           'Both strategies saw the same measurements. Exact means the forecast named just one completion vector and all four ticks matched. A set with two possibilities can cover the answer without being exact.','',
           '| World | Original family | Revision | Extra probes | Challenge misses | Exact before | Exact after |',
           '|---|---|---|---:|---:|---:|---:|']
    for w,s in scores['worlds'].items():
        a,b=s['baseline'],s['revision']
        lines.append(f'| {w} | {a["status"]} | {b["status"]} | {s["distinguish"]} | {s["challenge_mismatches"]} | {a["exact"]} | {b["exact"]} |')
    lines.extend(['',f'Additional exact forecasts across all six worlds — {scores["exact_gain"]:,}.','',
                  'The original model links the cost of kind zero to the kind that attracts a premium. The permitted edit changes only which kind attracts that premium. Each world starts again with the original rules.'])
    for w,log in run['worlds'].items():
        proposal=run['proposals'][w]
        row=scores['worlds'][w]
        result=pred['worlds'][w]['revision']
        lines.extend(['',f'## {w}',''])
        for phase in ('detect','distinguish'):
            for kind,n,tick in log[phase]:
                label='Detection' if phase=='detect' else 'Discrimination'
                lines.append(f'- {label} measured {n} job(s) of kind {kind} finishing at tick {tick}.')
        lines.append('')
        if proposal is None:
            if result['status']=='identified':
                lines.append('The measurements identified an original rule. No edit was needed.')
            elif result['status']=='ambiguous':
                lines.append('Two original rules still fit. Short probes cannot measure the pause before job three, so the forecast preserves both possibilities.')
            else:
                lines.append('No allowed edit explained the observations. The policy withheld all forecasts.')
        else:
            r,p,l,active=proposal['model']
            lines.extend([f'The proposed edit moves the {p}-tick premium from kind {r+1} to kind {active}. The kind-zero surcharge stays at {r} and the pause stays at {l}.','',
                          '| Job order | Committed ticks | Observed ticks | Match |','|---|---|---|---|'])
            for (jobs,expected),(_,observed) in zip(proposal['forecasts'],log['challenge']):
                match='yes' if expected==observed else 'no'
                lines.append(f'| {jobs} | {expected} | {observed} | {match} |')
            lines.extend(['','The proposal failed the challenge and was withdrawn before validation.' if row['challenge_mismatches'] else 'Both challenges matched. The proposal was retained for independent validation.'])
        metrics=row['revision']
        if metrics['forecast']:
            lines.append(f'Of 625 validation workloads, {metrics["coverage"]} fell within the forecast sets and {metrics["exact"]} were predicted exactly.')
    return '\n'.join(lines)+'\n'
