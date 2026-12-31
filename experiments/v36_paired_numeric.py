"""Exploratory numeric paired comparison; V36 is a bounded symbolic engine, not a text reasoner."""
import json, os, math
from pathlib import Path
from research.v36_composition import Composition, Config, Evidence, predict
from burhan.universal_agent import OpenAICompatibleChatAdapter

TASKS = [
 ("quadratic", lambda x:x*x-1),
 ("cubic", lambda x:x**3-x),
 ("rational", lambda x:1/(x*x+2)),
 ("absolute", lambda x:abs(x-1)),
 ("periodic", lambda x:math.sin(x)+1),
 ("mixed", lambda x:x*x+math.sin(x)),
 ("shifted", lambda x:(x-2)**2+1),
 ("rational2", lambda x:(x+1)/(x*x+1)),
 ("nested", lambda x:abs(x*x-2)),
 ("product", lambda x:(x+1)*math.sin(x)),
]
def main():
    path=Path("v36-paired-results.json")
    rows=[]
    adapter=OpenAICompatibleChatAdapter(base_url="https://api.cerebras.ai/v1", model="gpt-oss-120b", api_key=os.environ["CEREBRAS_API_KEY"], temperature=0, max_retries=0, min_request_interval_seconds=8, timeout=45)
    for i,(name,f) in enumerate(TASKS,1):
        xs=[j/2 for j in range(-6,7)]
        target=1.37
        evidence=[Evidence(x,f(x)) for x in xs]
        engine=Composition(Config(max_evaluations=20000,seed=35))
        engine.evidence=evidence
        model=engine.discover()
        val=predict(model,target) if model else None
        data=[[p.x,p.y] for p in evidence]
        q="Infer a simple mathematical function from these observations and predict y at x=1.37. Return only a JSON object with numeric key prediction. Observations: "+json.dumps(data)
        row={"id":i,"task":name,"truth":f(target),"v36_prediction":val,"v36_expression":model.render() if model else None,"v36_status":engine.status,"evaluations":engine.evaluations}
        for arm in ("standalone","v36_assisted"):
            prompt=q if arm=="standalone" else q+"\nA bounded symbolic search proposes this expression: "+(model.render() if model else "none")+". Its prediction is "+str(val)+". It is not guaranteed correct; check it."
            try:
                print("case",i,arm,flush=True)
                raw=adapter([{"role":"user","content":prompt}])
                row[arm]=raw
                try:
                    obj=json.loads(raw); pred=float(obj["prediction"])
                    row[arm+"_absolute_error"]=abs(pred-f(target)) if math.isfinite(pred) else None
                except (ValueError,TypeError,KeyError):
                    row[arm+"_parse_error"]=True
            except Exception as exc:
                row[arm+"_error"]=type(exc).__name__
                path.write_text(json.dumps({"status":"partial","rows":rows+[row]},indent=2))
                raise SystemExit(1)
            path.write_text(json.dumps({"status":"partial","rows":rows+[row]},indent=2))
        rows.append(row)
    path.write_text(json.dumps({"status":"complete","rows":rows},indent=2))
if __name__=="__main__": main()
