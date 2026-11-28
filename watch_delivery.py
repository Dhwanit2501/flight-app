"""Durable watch state + local notification outbox. No network access."""
import json,os,time,uuid
from pathlib import Path
ROOT=Path(__file__).with_name('watch-runtime')

def save(path,value):
    temp=path.with_name('.'+uuid.uuid4().hex+'.tmp')
    try:
        temp.write_text(json.dumps(value));temp.chmod(0o660);os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)

def load(watch):
    try:
        state=json.loads((ROOT/'state.json').read_text())
        watch.inside={tuple(k) for k in state['inside']}
        watch.last={tuple(k):v for k,v in state['last']}
    except (OSError,ValueError,KeyError,TypeError):pass

def commit(watch,notices):
    for notice in notices:
        save(ROOT/(uuid.uuid4().hex+'.json'),{'created':time.time(),'message':notice})
    save(ROOT/'state.json',{'inside':list(watch.inside),'last':list(watch.last.items())})

def pending():
    result=[]
    for p in sorted(ROOT.glob('*.json')):
        if p.name in ('state.json','delivered.json'):continue
        try:
            row=json.loads(p.read_text())
            if 0<=time.time()-row['created']<=300:result.append({'id':p.stem,**row})
            elif time.time()-row['created']>300:p.unlink(missing_ok=True)
        except (OSError,ValueError,KeyError,TypeError):continue
    return result

if __name__=='__main__':
    import sys
    if len(sys.argv)>1 and sys.argv[1]=='ack':
        for id in sys.argv[2:]:
            if len(id)==32 and all(c in '0123456789abcdef' for c in id):
                (ROOT/(id+'.json')).unlink(missing_ok=True)
    else:print(json.dumps(pending()))
