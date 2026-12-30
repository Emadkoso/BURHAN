"""Synthetic paired research smoke benchmark; not a blind external benchmark."""
import argparse
import csv
import random
import statistics
from burhan_research_v8 import search, evaluate, gate

def world(seed):
    rng=random.Random(seed)
    def rows(n):
        out=[]
        for _ in range(n):
            x=rng.uniform(-2,2)
            z=rng.uniform(-2,2)
            y=1.5*x*x+0.7*x*z+rng.gauss(0,0.3)
            out.append({"x":x,"z":z,"y":y})
        return out
    return rows(80),rows(40),rows(80)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--seeds",type=int,default=100)
    p.add_argument("--out",default="v8_results.csv")
    args=p.parse_args()
    if args.seeds<1: p.error("seeds must be positive")
    records=[]
    for seed in range(args.seeds):
        train,val,test=world(seed)
        result=search(train,val,"y",["x","z"],budget=24,max_terms=3)
        decision=gate(result,val,"y",max_mse=0.5)
        records.append({"seed":seed,"test_mse":evaluate(result,test,"y")["test_mse"],
                        "evaluations":result.evaluations,"decision":decision["decision"]})
    with open(args.out,"w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)
    print("mean test MSE:",statistics.mean(r["test_mse"] for r in records))
    print("candidate:",sum(r["decision"]=="CANDIDATE" for r in records),"/",args.seeds)
if __name__=="__main__": main()
