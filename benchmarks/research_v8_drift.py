"""Sequential synthetic drift experiment; no test labels used for refitting."""
import json
import random
from statistics import mean
from burhan_research_v8 import search, loss
from burhan_research_v8.drift import DriftMonitor, Ledger, refit_after_alert

def run(seed):
    rng=random.Random(seed)
    def rows(n, slope):
        out=[]
        for _ in range(n):
            x=rng.uniform(-2,2)
            out.append({"x":x,"y":slope*x+rng.gauss(0,0.15)})
        return out
    train,val=rows(120,2),rows(60,2)
    old=search(train,val,"y",["x"])
    reference=loss(old.model,val,"y")
    monitor=DriftMonitor(reference,window=20)
    stream=rows(40,2)+rows(160,-2)
    alert_at=None
    for i,row in enumerate(stream):
        if monitor.observe(old.model.predict(row),row["y"]):
            alert_at=i
            break
    if alert_at is None:
        return {"detected":False}
    # Collect new labeled observations after alert; reserve a separate future test.
    remaining=stream[alert_at+1:]
    if len(remaining)<100:
        return {"detected":True,"refit":False,"alert_at":alert_at}
    ledger=Ledger()
    new=refit_after_alert(monitor,ledger,old,remaining[:60],remaining[60:90],"y",["x"])
    test=remaining[90:]
    return {"detected":True,"refit":True,"alert_at":alert_at,
            "old_mse":loss(old.model,test,"y"),"new_mse":loss(new.model,test,"y"),
            "test_rows":len(test)}

if __name__=="__main__":
    results=[run(i) for i in range(20)]
    fitted=[r for r in results if r.get("refit")]
    print(json.dumps({"seeds":len(results),"detected":sum(r["detected"] for r in results),
          "refits":len(fitted),"mean_old_mse":mean(r["old_mse"] for r in fitted) if fitted else None,
          "mean_new_mse":mean(r["new_mse"] for r in fitted) if fitted else None,
          "runs":results},indent=2))
