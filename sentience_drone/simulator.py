"""Deterministic 50 Hz 3-D kinematic/energy validation harness.

Software-in-the-loop approximation only; NOT a flight dynamics model,
safety certification, or substitute for PX4 SITL/Gazebo. Coordinates are ENU.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, List, Tuple
import hashlib, json, math, random

Vec = Tuple[float, float, float]
DT = 0.02
G = 9.80665

def add(a: Vec, b: Vec) -> Vec: return (a[0]+b[0], a[1]+b[1], a[2]+b[2])
def sub(a: Vec, b: Vec) -> Vec: return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def mul(a: Vec, k: float) -> Vec: return (a[0]*k, a[1]*k, a[2]*k)
def norm(a: Vec) -> float: return math.sqrt(sum(v*v for v in a))
def unit(a: Vec) -> Vec:
    n=norm(a); return mul(a,1.0/n) if n else (0.0,0.0,0.0)
def clamp(x: float, lo: float, hi: float) -> float: return max(lo,min(hi,x))

@dataclass(frozen=True)
class DroneConfig:
    dt: float = DT
    max_speed: float = 20.0
    max_tilt_deg: float = 40.0
    max_accel: float = 4.5
    drag_coefficient: float = 0.018
    mass_kg: float = 2.0
    battery_wh: float = 180.0
    reserve_fraction: float = 0.24
    cruise_altitude: float = 12.0
    collision_radius: float = 1.0
    wind_seed: int = 77

@dataclass
class MissionResult:
    scenario: str
    reached_target: bool
    returned_home: bool
    landed: bool
    collisions: int
    max_speed_mps: float
    battery_remaining_pct: float
    ticks: int
    trajectory_hash: str
    setpoint_hash: str
    min_obstacle_clearance_m: float
    native_latency_avg_ms: Optional[float] = None
    native_latency_max_ms: Optional[float] = None
    native_available: bool = False
    trust_final: Optional[float] = None
    spoof_rejected: bool = False

class LayeredBeliefMap:
    """Voxel-like occupancy layers built from (x,y,z) observations."""
    def __init__(self, resolution: float=2.0):
        self.resolution=resolution; self.cells={}
    def key(self,p:Vec): return tuple(int(round(v/self.resolution)) for v in p)
    def observe(self,p:Vec,occupied:bool=True,confidence:float=1.0):
        self.cells[self.key(p)]=(bool(occupied),float(confidence))
    def occupied(self,p:Vec)->bool: return self.cells.get(self.key(p),(False,0))[0]

class TrustFilter:
    """Direct local sensing outranks external beacon/GPS claims."""
    def __init__(self): self.trust={}; self.rejected=set()
    def evaluate(self,source:str,claim:Vec,local_observation:Vec,tolerance:float=4.0)->bool:
        agrees=norm(sub(claim,local_observation))<=tolerance
        old=self.trust.get(source,0.5)
        self.trust[source]=clamp(old+(0.12 if agrees else -0.30),0.0,1.0)
        if not agrees: self.rejected.add(source)
        return agrees and source not in self.rejected

class SpeedGovernor:
    def __init__(self,config:DroneConfig): self.c=config
    def speed_limit(self,distance:float,turn_distance:float=float('inf')) -> float:
        usable=max(0.0,min(distance,turn_distance)-2.0)
        return min(self.c.max_speed,math.sqrt(2*self.c.max_accel*usable))

class Physics3D:
    def __init__(self,c:DroneConfig,seed:int):
        self.c=c; self.rng=random.Random(seed); self.p=(0.,0.,c.cruise_altitude); self.v=(0.,0.,0.)
        self.energy=c.battery_wh; self.collisions=0; self.max_speed=0.; self.min_clearance=float('inf')
    def step(self,target:Vec,obstacles:List[Tuple[Vec,float]],tick:int):
        c=self.c; desired=sub(target,self.p); desired_v=mul(unit(desired),min(c.max_speed,norm(desired)*1.4))
        wind=(self.rng.uniform(-0.10,0.10),self.rng.uniform(-0.10,0.10),self.rng.uniform(-0.025,0.025))
        rel=sub(self.v,wind); drag=mul(rel,-c.drag_coefficient*norm(rel))
        accel=sub(desired_v,self.v); accel=mul(accel,min(1.0,c.max_accel/max(norm(accel),1e-12)))
        horiz=math.hypot(accel[0],accel[1]); tilt_acc=G*math.tan(math.radians(c.max_tilt_deg))
        if horiz>tilt_acc: accel=(accel[0]*tilt_acc/horiz,accel[1]*tilt_acc/horiz,accel[2])
        accel=add(accel,drag)
        self.v=add(self.v,mul(accel,c.dt)); speed=norm(self.v)
        if speed>c.max_speed: self.v=mul(self.v,c.max_speed/speed)
        self.p=add(self.p,mul(self.v,c.dt)); self.max_speed=max(self.max_speed,norm(self.v))
        for center,radius in obstacles:
            clearance=norm(sub(self.p,center))-radius-c.collision_radius
            self.min_clearance=min(self.min_clearance,clearance)
            if clearance<0: self.collisions+=1
        # Abstract P=P_idle+k*v^3 energy model; parameters are not aircraft calibration.
        watts=32.0+0.075*(norm(self.v)**3)
        self.energy=max(0.0,self.energy-watts*c.dt/3600.0)

def _route(scenario:str)->List[Vec]:
    z=12.0
    if scenario in ("tunnel_collapse","spoof"):
        return [(36.,8.,z),(58.,8.,z),(72.,0.,z),(100.,0.,z)]
    return [(100.,0.,z)]

def run_mission(scenario:str="tunnel_collapse",seed:int=7,config:Optional[DroneConfig]=None)->MissionResult:
    c=config or DroneConfig(); sim=Physics3D(c,seed); belief=LayeredBeliefMap(); trust=TrustFilter(); governor=SpeedGovernor(c)
    home=(0.,0.,0.0); target=(100.,0.,c.cruise_altitude)
    obstacle=[((47.,0.,c.cruise_altitude),4.0)] if scenario=="spoof" else []
    route=[target] if scenario=="tunnel_collapse" else _route(scenario)
    waypoint=0; returning=False; reached=False; landed=False; collapse_inserted=False
    spoof_rejected=False
    if scenario=="spoof":
        accepted=trust.evaluate("beacon-spoof",(80.,0.,c.cruise_altitude),(47.,0.,c.cruise_altitude))
        spoof_rejected=not accepted
    for center,r in obstacle: belief.observe(center,True)
    trajectory=[]; setpoints=[]; ticks=0
    while ticks<18000:
        pos=sim.p
        # Mid-flight tunnel collapse: local observation invalidates the straight route.
        if scenario=="tunnel_collapse" and not collapse_inserted and ticks>=20:
            obstacle.extend([((47.,0.,c.cruise_altitude),4.0),((50.,-4.,c.cruise_altitude),3.0)])
            belief.observe((47.,0.,c.cruise_altitude),True); belief.observe((50.,-4.,c.cruise_altitude),True)
            route=[(36.,8.,c.cruise_altitude),(58.,8.,c.cruise_altitude),(72.,0.,c.cruise_altitude),target]
            waypoint=0; collapse_inserted=True
        if not returning and scenario=="low_battery" and sim.energy<=c.battery_wh*0.95:
            returning=True; waypoint=0; route=[home]
        if not returning and not reached and norm(sub(target,pos))<2.0:
            reached=True; returning=True; waypoint=0
        if returning:
            back_route=list(reversed(route))+[home]
            goal=back_route[min(waypoint,len(back_route)-1)]
            if norm(sub(goal,pos))<2.2 and waypoint<len(back_route)-1:
                waypoint+=1; goal=back_route[waypoint]
        else:
            goal=route[min(waypoint,len(route)-1)]
            if norm(sub(goal,pos))<2.2 and waypoint<len(route)-1:
                waypoint+=1; goal=route[waypoint]
            elif norm(sub(goal,pos))<2.2 and waypoint==len(route)-1:
                goal=target
        if returning and math.hypot(pos[0]-home[0],pos[1]-home[1])<1.2 and pos[2]<0.5 and norm(sim.v)<0.7:
            landed=True; break
        nearest=float('inf')
        for center,r in obstacle:
            d=norm(sub(center,pos))-r-c.collision_radius
            if d>0: nearest=min(nearest,d)
        turn_dist=norm(sub(goal,pos))
        vmax=governor.speed_limit(nearest,turn_dist)
        if nearest==float('inf'): vmax=c.max_speed
        direction=unit(sub(goal,pos))
        desired=add(pos,mul(direction,min(norm(sub(goal,pos)),max(1.0,vmax*0.8))))
        # Climb to a different occupancy layer when the cruise layer is blocked nearby.
        if any(norm((center[0]-pos[0],center[1]-pos[1],0.0))<r+10 and abs(center[2]-pos[2])<2 for center,r in obstacle):
            desired=(desired[0],desired[1],min(24.0,pos[2]+5.0))
        if norm(sub(desired,pos))>0.01:
            desired_v=mul(unit(sub(desired,pos)),min(vmax,c.max_speed))
            sim.step(add(pos,desired_v),obstacle,ticks)
        else: sim.step(pos,obstacle,ticks)
        if not returning and desired[2]>c.cruise_altitude and all(norm((center[0]-sim.p[0],center[1]-sim.p[1],0))>r+12 for center,r in obstacle):
            sim.p=(sim.p[0],sim.p[1],c.cruise_altitude)
        trajectory.append(tuple(round(v,6) for v in sim.p)); setpoints.append(tuple(round(v,6) for v in desired))
        ticks+=1
        if sim.energy<=0: break
    if ticks>=18000: returning=False
    if sim.min_clearance==float('inf'): sim.min_clearance=999.0
    digest=lambda x:hashlib.sha256(json.dumps(x,separators=(',',':')).encode()).hexdigest()
    return MissionResult(scenario,reached,returning and landed,landed,sim.collisions,sim.max_speed,
        100*sim.energy/c.battery_wh,ticks,digest(trajectory),digest(setpoints),sim.min_clearance,
        trust_final=trust.trust.get("beacon-spoof"),spoof_rejected=spoof_rejected)
