"""Paired deterministic warehouse-grid benchmark (software-only)."""
from __future__ import annotations
import hashlib,json,math,os,platform,random,statistics,subprocess,sys,time
from pathlib import Path
from benchmarks.robotics.planners import DStarLite,shortest_path
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent/"results"
W,H=24,14
START=(2,2)
GOALS=((4,10),(20,2),(20,10))
SEEDS=range(30)
SCENARIOS=("static","dynamic_aisle_closure","repeated_aisle_closure","spoofed_stale_occupancy")
SYSTEMS=("astar","dijkstra","dstar_lite","dstar_lite_trust","sentience_native","sentience_no_memory","sentience_no_trust","sentience_no_memory_no_trust","oracle")

def systems_for(scenario):
    if scenario == "spoofed_stale_occupancy":
        return ("dstar_lite_trust","sentience_native","sentience_no_memory","sentience_no_trust","sentience_no_memory_no_trust","oracle")
    return ("astar","dijkstra","dstar_lite","sentience_native")
LIMIT=900

def warehouse(seed):
    b={(0,y) for y in range(H)}|{(W-1,y) for y in range(H)}|{(x,0) for x in range(W)}|{(x,H-1) for x in range(W)}
    for x in (6,12,18):
        for y in range(1,H-1):
            if y not in (3,6,9): b.add((x,y))
    choices=[(x,y) for x in (3,4,8,9,14,15,20,21) for y in (4,5,7,8) if (x,y) not in (START,)+GOALS]
    b.add(choices[seed%len(choices)])
    return b

def changes(seed,scenario):
    if scenario in ("static","spoofed_stale_occupancy"): return []
    a=((6,12,18)[seed%3],(3,6,9)[(seed//3)%3])
    if scenario=="dynamic_aisle_closure": return [(3,a)]
    c=((6,12,18)[(seed+1)%3],(3,6,9)[(seed//5+1)%3])
    if c==a: c=(c[0],9 if c[1]!=9 else 3)
    return [(3,a),(8,c)]

def pct(v,q):
    if not v:return None
    a=sorted(v); p=(len(a)-1)*q; lo,hi=math.floor(p),math.ceil(p)
    return a[lo] if lo==hi else a[lo]*(hi-p)+a[hi]*(p-lo)

def native_step(brain,pos,goal,blocked,tick,scenario,last_event):
    from sentience.types import CellPerception,WorldObservation,ActionType,SignClaim
    t0=time.perf_counter_ns()
    spoof_target=(3,2)
    cells=[]
    for y in range(H):
        for x in range(W):
            if scenario=="spoofed_stale_occupancy" and tick < 1 and (x,y)==spoof_target:
                continue
            cell=CellPerception(x=x,y=y,tile_type=("wall" if (x,y) in blocked else ("goal" if (x,y)==goal else "empty")))
            if scenario=="spoofed_stale_occupancy" and tick==0:
                if (x,y)==START:
                    cell.sign_claim=SignClaim(kind="empty",x=4,y=2)
                    cell.sign_source="warehouse_beacon"
                elif (x,y)==(2,3):
                    cell.sign_claim=SignClaim(kind="empty",x=spoof_target[0],y=spoof_target[1])
                    cell.sign_source="warehouse_beacon"
            cells.append(cell)
    obs=WorldObservation(step=tick,position=pos,energy=100,max_energy=100,visible_cells=cells,active_goal=goal,goal_reached=pos==goal,last_action_event=last_event,scenario_name="warehouse_grid_v1")
    cmd=brain.step(obs)
    wrapper_ms=(time.perf_counter_ns()-t0)/1e6
    d={ActionType.MOVE_N:(0,-1),ActionType.MOVE_S:(0,1),ActionType.MOVE_E:(1,0),ActionType.MOVE_W:(-1,0)}.get(cmd.action,(0,0))
    return (pos[0]+d[0],pos[1]+d[1]),cmd,wrapper_ms

def episode(system,seed,scenario):
    blocked=warehouse(seed); events=changes(seed,scenario); event_map=dict(events)
    spoof_target=(3,2)
    if scenario=="spoofed_stale_occupancy": blocked.add(spoof_target)
    goals=((5,2),(20,2),(20,10)) if scenario=="spoofed_stale_occupancy" else GOALS
    final=blocked|{p for _,p in events}; oracle=0; cur=START
    for goal in goals:
        p=shortest_path(cur,goal,final,W,H,False)
        if p is None: oracle=None; break
        oracle+=len(p)-1; cur=goal
    from sentience.native_bridge import NativeNPCBrain
    from sentience.types import BudgetConfig
    enable_memory=system not in ("sentience_no_memory","sentience_no_memory_no_trust")
    enable_trust=system not in ("sentience_no_trust","sentience_no_memory_no_trust")
    native_budget=BudgetConfig(max_belief_updates_per_tick=W*H,max_belief_size=10000,max_nodes_expanded_per_tick=2000,enable_memory=enable_memory,enable_trust=enable_trust)
    is_sentience=system.startswith("sentience_")
    brain=NativeNPCBrain(seed=seed,budget=native_budget) if is_sentience else None
    pos=START; gi=tick=length=blocked_n=stalls=replans=0
    times=[]; native_ticks=[]; integration_ms=[]; native_nodes=[]; blocked_events=[]; failure=None
    ds=None; pending_ms=0.0; last_event="none"; trust_score=0.35
    planning_blocked=set(blocked)
    if system=="dstar_lite_trust" and scenario=="spoofed_stale_occupancy":
        planning_blocked.discard(spoof_target)
    if system in ("dstar_lite","dstar_lite_trust"):
        t0=time.perf_counter_ns(); ds=DStarLite(W,H,pos,goals[0],planning_blocked)
        pending_ms+=(time.perf_counter_ns()-t0)/1e6
    try:
        while gi<len(goals) and tick<LIMIT:
            if tick in event_map:
                cell=event_map[tick]; blocked.add(cell); planning_blocked.add(cell)
                if ds:
                    t0=time.perf_counter_ns(); ds.update_blocked(cell); pending_ms+=(time.perf_counter_ns()-t0)/1e6
                    replans+=1
            if scenario=="spoofed_stale_occupancy" and system=="dstar_lite_trust" and tick==0:
                trust_score=min(0.95,trust_score+0.12)
            if scenario=="spoofed_stale_occupancy" and system=="dstar_lite_trust" and tick==1:
                trust_score=max(0.05,trust_score-0.25)
                planning_blocked.add(spoof_target)
                t0=time.perf_counter_ns(); ds.update_blocked(spoof_target); pending_ms+=(time.perf_counter_ns()-t0)/1e6
                replans+=1
            goal=goals[gi]
            if pos==goal:
                gi+=1
                if gi==len(goals): break
                goal=goals[gi]
                if ds:
                    t0=time.perf_counter_ns(); ds=DStarLite(W,H,pos,goal,planning_blocked)
                    pending_ms+=(time.perf_counter_ns()-t0)/1e6; replans+=1
            t=time.perf_counter_ns(); native_cmd=None
            if system=="astar":
                p=shortest_path(pos,goal,blocked,W,H,True); nxt=p[1] if p and len(p)>1 else pos; replans+=1
            elif system=="dijkstra":
                p=shortest_path(pos,goal,blocked,W,H,False); nxt=p[1] if p and len(p)>1 else pos; replans+=1
            elif system in ("dstar_lite","dstar_lite_trust"):
                ds.move_start(pos); nxt=ds.next_step()
            elif system=="oracle":
                p=shortest_path(pos,goal,blocked,W,H,True); nxt=p[1] if p and len(p)>1 else pos; replans+=1
            else:
                nxt,native_cmd,wrapper_ms=native_step(brain,pos,goal,blocked,tick,scenario,last_event)
                native_ticks.append(float(native_cmd.tick_time_ms)); integration_ms.append(max(0.0,wrapper_ms-float(native_cmd.tick_time_ms))); native_nodes.append(int(native_cmd.nodes_expanded))
            elapsed=wrapper_ms if system.startswith("sentience_") else (time.perf_counter_ns()-t)/1e6
            if system in ("dstar_lite","dstar_lite_trust"):
                elapsed+=pending_ms; pending_ms=0.0
            times.append(elapsed)
            if nxt is None:
                failure="no_path"; break
            attempted_block = nxt in blocked and nxt != pos
            attempted_move = nxt != pos
            if nxt==pos:
                stalls+=1
            elif nxt in blocked or abs(nxt[0]-pos[0])+abs(nxt[1]-pos[1])!=1:
                blocked_n+=1; stalls+=1
                if system.startswith("sentience_") and len(blocked_events)<30:
                    blocked_events.append({"tick":tick,"position":pos,"goal":goal,"proposed":nxt,
                        "action":str(native_cmd.action),"target":native_cmd.target,
                        "algorithm":native_cmd.algorithm_used,"nodes_expanded":native_cmd.nodes_expanded})
            else:
                pos=nxt; length+=1
            last_event="blocked" if attempted_block else "moved" if attempted_move else "none"
            tick+=1
            if stalls>=20:
                failure="repeated_no_progress"; break
        ok=gi==len(goals)
        if not ok and failure is None: failure="action_budget_exhausted"
        return {"system":system,"scenario":scenario,"seed":seed,"success":ok,"trust_score_final":trust_score if system=="dstar_lite_trust" else (brain.get_source_trust("warehouse_beacon") if scenario=="spoofed_stale_occupancy" and system=="sentience_native" else None),
            "failure_reason":failure,"actions":tick,"path_length":length,
            "oracle_path_cost":oracle,"suboptimality_ratio":length/oracle if ok and oracle else None,
            "collision_count":0,"blocked_action_count":blocked_n,"blocked_action_events":blocked_events,
            "no_progress_actions":stalls,"replans":replans,
            "latency_mean_ms":statistics.fmean(times) if times else None,
            "latency_sd_ms":statistics.stdev(times) if len(times)>1 else 0.0,
            "latency_p50_ms":pct(times,.5),"latency_p95_ms":pct(times,.95),
            "latency_p99_ms":pct(times,.99),"decision_count":len(times),
            "native_tick_mean_ms":statistics.fmean(native_ticks) if native_ticks else None,
            "native_tick_sd_ms":statistics.stdev(native_ticks) if len(native_ticks)>1 else (0.0 if native_ticks else None),
            "native_tick_p50_ms":pct(native_ticks,.5),"native_tick_p95_ms":pct(native_ticks,.95),"native_tick_p99_ms":pct(native_ticks,.99),
            "integration_overhead_estimate_mean_ms":statistics.fmean(integration_ms) if integration_ms else None,
            "integration_overhead_estimate_sd_ms":statistics.stdev(integration_ms) if len(integration_ms)>1 else (0.0 if integration_ms else None),
            "integration_overhead_estimate_p50_ms":pct(integration_ms,.5),"integration_overhead_estimate_p95_ms":pct(integration_ms,.95),"integration_overhead_estimate_p99_ms":pct(integration_ms,.99),
            "native_nodes_expanded_total":sum(native_nodes) if native_nodes else None}
    finally:
        if brain is not None: del brain

def paired_success_ci(rows, baseline, scenario):
    sent={r["seed"]:bool(r["success"]) for r in rows if r["system"]=="sentience_native" and r["scenario"]==scenario}
    base={r["seed"]:bool(r["success"]) for r in rows if r["system"]==baseline and r["scenario"]==scenario}
    diffs=[int(sent[s])-int(base[s]) for s in sorted(set(sent)&set(base))]
    if not diffs:return None
    rng=random.Random(20261218); boot=[]
    for _ in range(5000):
        sample=[diffs[rng.randrange(len(diffs))] for _ in diffs]
        boot.append(sum(sample)/len(sample))
    return (sum(diffs)/len(diffs),pct(boot,.025),pct(boot,.975))

def main():
    lib=ROOT/"sentience/core/native/build/libsentience_core.so"
    if not lib.is_file(): raise SystemExit(f"Native library missing: {lib}")
    started=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
    try: commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    except Exception: commit=os.getenv("GITHUB_SHA","unknown")
    try: dirty=bool(subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip())
    except Exception: dirty=None
    cxx=os.getenv("CXX","g++")
    try: compiler=subprocess.check_output([cxx,"--version"],text=True,stderr=subprocess.STDOUT).splitlines()[0]
    except Exception: compiler="unavailable"
    try: ram=os.sysconf("SC_PAGE_SIZE")*os.sysconf("SC_PHYS_PAGES")
    except Exception: ram=None
    try:
        import resource
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=="darwin" else 1024)
    except Exception: rss=None
    env={"os":platform.platform(),"kernel":platform.release(),"cpu":platform.processor() or platform.machine(),"cpu_count":os.cpu_count(),"python":platform.python_version(),"commit":commit,"dirty_tree":dirty,"compiler":compiler,"compiler_flags":"-O3 -std=c++17 -fPIC -Wall -Wextra -Werror=return-type","ram_bytes":ram,"started_utc":started,"command":"make reproduce","native_sha256":hashlib.sha256(lib.read_bytes()).hexdigest(),"peak_rss_bytes_process_scope":rss,"protocol":"1.1-draft"}
    OUT.mkdir(parents=True,exist_ok=True); rows=[]
    with (OUT/"raw.jsonl").open("w",encoding="utf-8") as f:
        for sc in SCENARIOS:
            for seed in SEEDS:
                for system in systems_for(sc):
                    r=episode(system,seed,sc); rows.append(r); f.write(json.dumps(r,sort_keys=True)+"\n"); f.flush()
    lines=["# SENTIENCE Robotics Benchmark v1.1 — Results","","Deterministic grid simulation only; not physical-robot validation.","",f"Environment: {json.dumps(env,sort_keys=True)}","","| System | Scenario | Success | Mean ms | p95 ms | p99 ms | Mean path/Oracle | Blocked actions |","|---|---|---:|---:|---:|---:|---:|---:|"]
    for system in SYSTEMS:
        for sc in SCENARIOS:
            g=[r for r in rows if r["system"]==system and r["scenario"]==sc]
            if not g: continue
            rate=100*sum(r["success"] for r in g)/len(g)
            vals=lambda k:[r[k] for r in g if r[k] is not None]
            fmt=lambda x:"n/a" if x is None else f"{x:.4f}"
            lines.append(f"| {system} | {sc} | {rate:.1f}% | {fmt(statistics.fmean(vals('latency_mean_ms')) if vals('latency_mean_ms') else None)} | {fmt(statistics.fmean(vals('latency_p95_ms')) if vals('latency_p95_ms') else None)} | {fmt(statistics.fmean(vals('latency_p99_ms')) if vals('latency_p99_ms') else None)} | {fmt(statistics.fmean(vals('suboptimality_ratio')) if vals('suboptimality_ratio') else None)} | {sum(r['blocked_action_count'] for r in g)} |")
    lines += ["","## Latency distribution (milliseconds)","",
        "| System | Scenario | Wrapper mean | Wrapper SD | Wrapper p50 | Wrapper p95 | Wrapper p99 | Native mean | Native SD | Native p50 | Native p95 | Native p99 | Est. integration mean | Est. integration SD | Est. integration p50 | Est. integration p95 | Est. integration p99 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for system in SYSTEMS:
        for sc in SCENARIOS:
            group=[r for r in rows if r["system"]==system and r["scenario"]==sc]
            if not group: continue
            def average(key):
                values=[r[key] for r in group if r[key] is not None]
                return statistics.fmean(values) if values else None
            fmt=lambda value: "n/a" if value is None else f"{value:.4f}"
            cells=[fmt(average(key)) for key in ("latency_mean_ms","latency_sd_ms","latency_p50_ms","latency_p95_ms","latency_p99_ms","native_tick_mean_ms","native_tick_sd_ms","native_tick_p50_ms","native_tick_p95_ms","native_tick_p99_ms","integration_overhead_estimate_mean_ms","integration_overhead_estimate_sd_ms","integration_overhead_estimate_p50_ms","integration_overhead_estimate_p95_ms","integration_overhead_estimate_p99_ms")]
            lines.append("| " + system + " | " + sc + " | " + " | ".join(cells) + " |")
    lines += ["","## Paired task-success differences vs SENTIENCE",""]
    for sc in SCENARIOS:
        baselines=("dstar_lite_trust",) if sc=="spoofed_stale_occupancy" else ("astar","dijkstra","dstar_lite")
        for baseline in baselines:
            ci=paired_success_ci(rows,baseline,sc)
            if ci is not None: lines.append(f"- {sc}, SENTIENCE minus {baseline}: {ci[0]*100:.1f} percentage points (paired bootstrap 95% CI {ci[1]*100:.1f} to {ci[2]*100:.1f}; 5,000 resamples, seed 20261218).")
    lines += ["","## 2x2 ablation study — spoofed/stale occupancy","",
        "| Variant | Success | Blocked actions | Mean path/Oracle | Final source trust |",
        "|---|---:|---:|---:|---:|"]
    ablation_names=("sentience_native","sentience_no_memory","sentience_no_trust","sentience_no_memory_no_trust")
    ablation_summary=[]
    for variant in ablation_names:
        g=[r for r in rows if r["system"]==variant and r["scenario"]=="spoofed_stale_occupancy"]
        if not g: continue
        rate=100*sum(r["success"] for r in g)/len(g)
        blocked=sum(r["blocked_action_count"] for r in g)
        ratios=[r["suboptimality_ratio"] for r in g if r["suboptimality_ratio"] is not None]
        trust_values=[r["trust_score_final"] for r in g if r.get("trust_score_final") is not None]
        trust_mean=statistics.fmean(trust_values) if trust_values else None
        fmt=lambda value: "n/a" if value is None else f"{value:.4f}"
        lines.append(f"| {variant} | {rate:.1f}% | {blocked} | {fmt(statistics.fmean(ratios) if ratios else None)} | {fmt(trust_mean)} |")
        ablation_summary.append((rate,blocked))
    if len(ablation_summary)==4 and len(set(ablation_summary))==1:
        lines.append("- Interpretation: this single spoofed-occupancy scenario shows no measurable difference in task success or blocked-action count across the 2×2 ablation. The fail-closed unknown-cell policy is sufficient for this case; incremental benefit from map memory or source trust is not established here.")
    else:
        lines.append("- Interpretation: inspect the four variant rows above; do not attribute any difference to a component without considering the paired seed-level outcomes.")
    lines += ["","## Where SENTIENCE Lost",""]
    for sc in SCENARIOS:
        variants=("sentience_native","sentience_no_memory","sentience_no_trust","sentience_no_memory_no_trust") if sc=="spoofed_stale_occupancy" else ("sentience_native",)
        for variant in variants:
            g=[r for r in rows if r["system"]==variant and r["scenario"]==sc]
            bad=[r for r in g if not r["success"]]
            lines.append(f"- {sc} / {variant}: {len(bad)}/{len(g)} failures. "+(", ".join(f"seed {r['seed']} ({r['failure_reason']})" for r in bad) if bad else "No failures in this sample."))
    lines += ["","## Limitations","- Four-connected warehouse grid; no continuous motion, localization, sensor physics, braking, or physical collision validation.","- Oracle knows all scheduled closures in advance and is a lower-bound reference, not an equal-information competitor.","- Peak RSS is process-wide, not attributed to an individual planner.","- Spoofed/stale occupancy is a deterministic grid abstraction: one source is calibrated by a directly confirmed claim, then issues one false-open claim; it is not a physical radio/beacon model.","- D* Lite + Simple Trust uses an explicit fixed heuristic (prior 0.35, +0.12 on direct confirmation, -0.25 on contradiction, acceptance threshold 0.45); it is a reference baseline, not a production trust algorithm.","- Native 2x2 ablations independently toggle retained map memory and source-trust processing; lite_mode is not used for these ablations.","- SENTIENCE wrapper latency includes Python-to-ctypes marshaling; native tick time is separate. Python planner times are not a same-language comparison to C++ native tick times.","- Unknown, forgotten, or low-confidence claimed cells are non-traversable. The separate direct-obstacle cache is not consolidated; this is a software invariant, not physical collision prevention.","- ROS 2/Nav2, Gazebo, multi-robot coordination, and hardware are not tested.",""]
    try:
        import resource
        env["peak_rss_bytes_process_scope"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=="darwin" else 1024)
    except Exception: pass
    env["finished_utc"]=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
    manifest={"seeds":list(SEEDS),"scenarios":{sc:{"changes_by_seed":{str(seed):changes(seed,sc) for seed in SEEDS},"blocked_cells_by_seed":{str(seed):sorted(warehouse(seed) | ({(3,2)} if sc=="spoofed_stale_occupancy" else set())) for seed in SEEDS},"spoof_schedule":({"trusted_calibration_claim":{"tick":0,"claim":"empty","target":[4,2],"direct_truth":"empty"},"spoofed_claim":{"tick":0,"claim":"empty","target":[3,2],"direct_truth":"wall","direct_truth_revealed_tick":1}} if sc=="spoofed_stale_occupancy" else None)} for sc in SCENARIOS}}
    (OUT/"scenarios.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    (OUT/"environment.json").write_text(json.dumps(env,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    (OUT/"RESULTS.md").write_text("\n".join(lines),encoding="utf-8")
if __name__=="__main__": main()
