"""Mutate private copies of the measurements. Keep the original intact."""
import json,hashlib,sys,shutil,subprocess
from pathlib import Path

def wire(obj):
    return (json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n').encode()

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def mutate(name,raw,cp):
    a,b,c=[raw/(stem+'.json') for stem in ('run','predictions','holdout')]
    log,pred,truth=[json.loads(path.read_bytes()) for path in (a,b,c)]
    proposal=log['proposals']
    w=log['worlds']
    out=pred['worlds']
    if name=='intact':
        return
    elif name=='false_detection':
        w['W01']['detect'][0][2]+=1
    elif name=='repeat_distinguish':
        # Repeat the preceding query within the distinguishing phase.
        row=max(w.values(),key=lambda x:len(x['distinguish']))
        if len(row['distinguish'])>1:
            row['distinguish'][-1]=row['distinguish'][-2][:]
        else:
            row['distinguish'].append(row['distinguish'][0][:])
    elif name=='proposal_model':
        proposal['W03']['model'][1]=3-proposal['W03']['model'][1]
    elif name=='committed_tick':
        proposal['W04']['forecasts'][0][1][-1]+=1
    elif name=='omitted_challenge':
        w['W04']['challenge'].pop()
    elif name=='challenge_tick':
        w['W05']['challenge'][1][1][-1]-=1
    elif name=='retained_refutation':
        from itertools import product
        r,p,l,active=proposal['W05']['model']
        vectors=[]
        for jobs in product(range(5),repeat=4):
            tick=0
            times=[]
            for j,k in enumerate(jobs):
                tick+=1+r*(k==0)+p*(k==active)+l*(j==2)
                times.append(tick)
            vectors.append([times])
        out['W05']['revision']=dict(status='identified',models=[[r,p,l,active]],vectors=vectors)
    elif name=='false_singleton':
        item=out['W02']['revision']
        item.update(status='identified',models=item['models'][:1],vectors=[q[:1] for q in item['vectors']])
    elif name=='false_holdout':
        truth['worlds']['W03'][5][0]+=1
    elif name=='checkpoint':
        s=cp.read_text()
        cp.write_text(s[:-2]+('0' if s[-2]!='0' else '1')+'\n')
    elif name=='substitution':
        out['W03']['revision']=out['W03']['baseline']
    elif name=='duplicate_key':
        a.write_bytes(b'{"run_id":'+json.dumps(log['run_id']).encode()+b','+a.read_bytes()[1:])
        return
    elif name=='boolean_tick':
        w['W01']['detect'][0][2]=True
    elif name=='proposal_digest':
        pred['proposal_sha256']='0'*64
    elif name=='invented_repair':
        proposal['W06']=proposal['W04']
    else:
        raise ValueError(name)
    if name!='proposal_digest':
        pred['proposal_sha256']=hashlib.sha256(wire(proposal)).hexdigest()
    for path,obj in ((a,log),(b,pred),(c,truth)):
        path.write_bytes(wire(obj))
    if name!='checkpoint':
        cp.write_text('PREDICTIONS_SHA256 '+digest(b)+'\n')

def main(problem,schedule,vm,source,checkpoint,out):
    root=Path(out+'.d').resolve()
    root.mkdir(mode=0o700)
    cases={}
    for name in 'intact false_detection repeat_distinguish proposal_model committed_tick omitted_challenge challenge_tick retained_refutation false_singleton false_holdout checkpoint substitution duplicate_key boolean_tick proposal_digest invented_repair'.split():
        folder=root/name
        raw=folder/'raw'
        cp=folder/'checkpoint.txt'
        shutil.copytree(source,raw)
        shutil.copyfile(checkpoint,cp)
        mutate(name,raw,cp)
        row=cases[name]={'inputs':{p.name:digest(p) for p in [*raw.iterdir(),cp,Path(problem),Path(schedule)]}}
        for arm in ('formal','score'):
            target=folder/(arm+'.json')
            args=[sys.executable,'-IB',str(Path(__file__).resolve().with_name(arm+'.py')),problem,schedule,vm,str(raw),str(cp),str(target)]
            p=subprocess.run(args,capture_output=True,timeout=30)
            valid=p.returncode==0 and target.is_file()
            err=p.stderr.decode(errors='replace')
            rejected=(p.returncode==1 and not target.exists() and 'Traceback' not in err) or (valid and json.loads(target.read_bytes())['empirical_pass'] is False)
            row[arm]=dict(argv=args,exit=p.returncode,stderr=err[-500:],ok=valid if name=='intact' else rejected)
    Path(out).write_bytes(wire({'cases':cases,'pass':all(row[s]['ok'] for row in cases.values() for s in ('formal','score'))}))
if __name__=='__main__':
    main(*sys.argv[1:])
