#!/usr/bin/env python3
"""Hard headless benchmark (no Unity). Standard library only; SENTIENCE is optional."""
import argparse, heapq, json, math, random, time
from collections import deque

W = H = 31
VISION, MAX_E, MAX_STEPS = 3, 100.0, 500
HAZ_DMG, CACHE_GAIN = 15.0, 35.0
SHIFTS = (40, 90, 150)
D4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def inb(c): return 0 <= c[0] < W and 0 <= c[1] < H


class Env:
    def __init__(self, seed):
        self.rng = random.Random(seed)
        while not self._build(): pass
        self.pos, self.energy, self.has_key = (1, 1), MAX_E, False
        self.step_i, self.hazard_hits, self.last_event, self.last_damage = 0, 0, "none", 0.0
        self.done = self.dead = self.reached = False

    def _flood(self, walls, door_open=True):
        seen, q = {(1, 1)}, deque([(1, 1)])
        while q:
            c = q.popleft()
            for d in D4:
                n = (c[0] + d[0], c[1] + d[1])
                if inb(n) and n not in walls and n not in seen and (door_open or n != self.door):
                    seen.add(n); q.append(n)
        return seen

    def _build(self):
        r = self.rng
        walls = {(x, y) for x in range(W) for y in range(H)
                 if x in (0, W - 1) or y in (0, H - 1) or (r.random() < 0.20 and max(x, y) > 3)}
        self.goal = (r.randint(21, 28), r.randint(21, 28))
        gx, gy = self.goal
        dx, dy = r.choice(D4)
        self.door, outside = (gx + dx, gy + dy), (gx + 2 * dx, gy + 2 * dy)
        for ax in (-1, 0, 1):
            for ay in (-1, 0, 1):
                walls.add((gx + ax, gy + ay))
        walls -= {self.goal, self.door, outside}
        comp = self._flood(walls)
        walls |= {(x, y) for x in range(W) for y in range(H) if (x, y) not in comp}
        if self.goal not in comp or outside not in self._flood(walls, door_open=False): return False
        free = sorted(comp - {(1, 1), self.goal, self.door, outside})
        far = [c for c in free if abs(c[0] - 1) + abs(c[1] - 1) >= 18 and c not in
               {(gx + a, gy + b) for a in range(-2, 3) for b in range(-2, 3)}]
        if len(far) < 5: return False
        self.key = r.choice(far)
        pool = [c for c in free if c != self.key and max(abs(c[0] - 1), abs(c[1] - 1)) > 2]
        r.shuffle(pool)
        self.walls = walls
        self.hazards = set(pool[: int(0.05 * len(free))])
        pool = pool[len(self.hazards):]
        self.caches, pool = set(pool[:6]), pool[6:]
        self.signs = {}
        wrong = [c for c in pool if abs(c[0] - gx) + abs(c[1] - gy) > 12]
        for i in range(7):
            kind = "goal" if i < 5 else "key"
            self.signs[pool[i]] = (kind, r.choice(wrong), "liar_a" if i % 2 else "liar_b")
        for i, (kind, tgt) in enumerate([("key", self.key), ("key", self.key), ("goal", self.goal)]):
            self.signs[pool[7 + i]] = (kind, tgt, "honest_1")
        self.hazards -= set(self.signs); self.caches -= set(self.signs)
        return True

    def tile(self, c, has_key):
        if c in self.walls: return "wall"
        if c in self.hazards: return "hazard"
        if c in self.caches: return "cache"
        if c in self.signs: return "sign"
        if c == self.key and not has_key: return "key"
        if c == self.door and not has_key: return "door"
        if c == self.goal: return "goal"
        return "empty"

    def visible(self):
        out = {}
        for dx in range(-VISION, VISION + 1):
            for dy in range(-VISION, VISION + 1):
                c = (self.pos[0] + dx, self.pos[1] + dy)
                if inb(c): out[c] = self.tile(c, self.has_key)
        return out

    def full_map(self):
        return {(x, y): self.tile((x, y), self.has_key) for x in range(W) for y in range(H)}

    def _shift(self):
        r = self.rng
        cand = [c for c in self.walls if 2 < c[0] < W - 3 and 2 < c[1] < H - 3
                and max(abs(c[0] - self.goal[0]), abs(c[1] - self.goal[1])) > 2]
        for c in r.sample(cand, 3): self.walls.discard(c)
        free = [(x, y) for x in range(2, W - 2) for y in range(2, H - 2)
                if (x, y) not in self.walls and (x, y) not in (self.key, self.goal, self.door, self.pos)
                and (x, y) not in self.signs]
        closed = 0
        for c in r.sample(free, len(free)):
            self.walls.add(c)
            ok = len(self._flood(self.walls)) == (W * H - len(self.walls))
            if ok: closed += 1
            else: self.walls.discard(c)
            if closed == 5: break

    def act(self, d):
        if self.done: return
        if self.step_i in SHIFTS: self._shift()
        self.step_i += 1
        self.last_damage, self.last_event = 0.0, "none"
        n = (self.pos[0] + d[0], self.pos[1] + d[1])
        if d != (0, 0):
            if not inb(n) or n in self.walls or (n == self.door and not self.has_key):
                self.last_event = "blocked"
            else:
                self.pos, self.last_event = n, "moved"
                self.energy -= 1
                if n in self.hazards:
                    self.energy -= HAZ_DMG; self.last_damage = HAZ_DMG; self.hazard_hits += 1; self.last_event = "hazard"
                if n in self.caches:
                    self.energy = min(MAX_E, self.energy + CACHE_GAIN); self.caches.discard(n); self.last_event = "collected_cache"
                if n == self.key and not self.has_key:
                    self.has_key = True; self.last_event = "picked_key"
                if n == self.goal and self.has_key:
                    self.reached = self.done = True; self.last_event = "goal_reached"
        if self.energy <= 0 and not self.reached: self.dead = self.done = True
        if self.step_i >= MAX_STEPS: self.done = True


class Planner:
    def __init__(self, max_nodes): self.known, self.max_nodes = {}, max_nodes
    def cost(self, c, has_key):
        t = self.known.get(c)
        if t == "wall" or (t == "door" and not has_key): return None
        return 1 + (14 if t == "hazard" else 0)
    def path_dir(self, start, goal, has_key):
        pq, best, prev, exp = [(0, start)], {start: 0}, {}, 0
        closest, closest_h = start, 10**9
        while pq:
            _, cur = heapq.heappop(pq)
            if cur == goal: closest = goal; break
            exp += 1
            h = abs(cur[0] - goal[0]) + abs(cur[1] - goal[1])
            if h < closest_h: closest, closest_h = cur, h
            if self.max_nodes and exp > self.max_nodes: break
            for d in D4:
                n = (cur[0] + d[0], cur[1] + d[1])
                if not inb(n): continue
                k = self.cost(n, has_key)
                if k is None: continue
                g = best[cur] + k
                if g < best.get(n, 1e9):
                    best[n], prev[n] = g, cur
                    heapq.heappush(pq, (g + abs(n[0] - goal[0]) + abs(n[1] - goal[1]), n))
        c = closest
        if c == start: return None
        while prev[c] != start: c = prev[c]
        return (c[0] - start[0], c[1] - start[1])
    def frontier(self, pos, has_key):
        q, seen = deque([pos]), {pos}
        while q:
            cur = q.popleft()
            for d in D4:
                n = (cur[0] + d[0], cur[1] + d[1])
                if n in seen or not inb(n): continue
                t = self.known.get(n)
                if t is None: return n
                if t == "wall" or (t == "door" and not has_key): continue
                seen.add(n); q.append(n)
        return None
    def find(self, kind):
        return next((c for c, v in self.known.items() if v == kind), None)
    def nearest_cache(self, pos):
        cs = [c for c, v in self.known.items() if v == "cache"]
        return min(cs, key=lambda c: abs(c[0] - pos[0]) + abs(c[1] - pos[1])) if cs else None


class PlainAStar(Planner):
    name = "plain_astar"
    def __init__(self, seed, max_nodes): super().__init__(max_nodes)
    def observe(self, env): self.known.update(env.visible())
    def target(self, env):
        if env.energy < 45 and self.nearest_cache(env.pos): return self.nearest_cache(env.pos)
        want = "goal" if env.has_key else "key"
        return self.find(want) or self.frontier(env.pos, env.has_key)
    def act(self, env):
        self.observe(env)
        t = self.target(env)
        return (self.path_dir(env.pos, t, env.has_key) if t else None) or (0, 0)


class Oracle(PlainAStar):
    name = "oracle"
    def __init__(self, seed, max_nodes): super().__init__(seed, 0)
    def observe(self, env): self.known = env.full_map()


class TrustingAStar(PlainAStar):
    name = "trusting_astar"
    def __init__(self, seed, max_nodes):
        super().__init__(seed, max_nodes); self.claims, self.refuted = {}, set()
    def observe(self, env):
        vis = env.visible(); self.known.update(vis)
        for c in vis:
            if c in env.signs:
                kind, tgt, _ = env.signs[c]; self.claims[kind] = tgt
        self.refuted |= {t for t in list(self.claims.values()) if t in vis and vis[t] not in ("key", "goal", "door")}
    def target(self, env):
        if env.energy < 45 and self.nearest_cache(env.pos): return self.nearest_cache(env.pos)
        want = "goal" if env.has_key else "key"
        seen = self.find(want)
        if seen: return seen
        c = self.claims.get(want)
        if c and c not in self.refuted: return c
        return self.frontier(env.pos, env.has_key)


class SentiencePy:
    name = "sentience_py"
    def __init__(self, seed, max_nodes):
        from sentience.brain import NPCBrain
        from sentience.types import BudgetConfig
        self.brain = NPCBrain(ticks_per_game_day=86400, seed=seed, max_energy=MAX_E,
                              budget=BudgetConfig(max_nodes_expanded_per_tick=max_nodes or 10**6))
    def act(self, env):
        from sentience.types import ACTION_DELTAS, CellPerception, SignClaim, WorldObservation
        cells = []
        for c, t in env.visible().items():
            kw = {}
            if t == "sign":
                k, tgt, src = env.signs[c]; kw = dict(sign_claim=SignClaim(k, tgt[0], tgt[1]), sign_source=src)
            if t == "hazard" and c == env.pos: kw["hazard_damage"] = HAZ_DMG
            cells.append(CellPerception(x=c[0], y=c[1], tile_type=t, **kw))
        obs = WorldObservation(step=env.step_i, position=env.pos, energy=env.energy, max_energy=MAX_E,
                               visible_cells=cells, last_action_event=env.last_event,
                               last_damage=env.last_damage, active_goal=None, has_key=env.has_key,
                               scenario_name="hardest_test")
        return ACTION_DELTAS[self.brain.step(obs).action]


def run(cls, seed, max_nodes):
    env = Env(seed); ag = cls(seed, max_nodes); t0 = time.perf_counter()
    while not env.done: env.act(ag.act(env))
    ms = (time.perf_counter() - t0) * 1000 / max(1, env.step_i)
    return dict(ok=env.reached, steps=env.step_i, dead=env.dead, haz=env.hazard_hits, ms=ms,
                timeout=not env.reached and not env.dead)


def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * (c - m), 1), round(100 * (c + m), 1)


def sign_test(a, b):
    w, l = sum(x and not y for x, y in zip(a, b)), sum(y and not x for x, y in zip(a, b))
    n = w + l
    if n == 0: return w, l, 1.0
    p = sum(math.comb(n, i) for i in range(0, min(w, l) + 1)) / 2 ** n * 2
    return w, l, min(1.0, p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=60)
    ap.add_argument("--max-nodes", type=int, default=200)
    ap.add_argument("--json", default=None)
    ap.add_argument("--no-signs", action="store_true")
    ap.add_argument("--no-shifts", action="store_true")
    ap.add_argument("--energy", type=float, default=100.0)
    a = ap.parse_args()
    global MAX_E, SHIFTS
    MAX_E = a.energy
    if a.no_shifts: SHIFTS = ()
    if a.no_signs:
        _init = Env.__init__
        def _no_signs(self, seed):
            _init(self, seed); self.signs = {}
        Env.__init__ = _no_signs
    classes = [Oracle, PlainAStar, TrustingAStar]
    try:
        import sentience
        classes.append(SentiencePy)
    except ImportError:
        print("(sentience not installed: running baselines only)")
    res = {c.name: [run(c, s, a.max_nodes) for s in range(a.seeds)] for c in classes}
    print(f"seeds={a.seeds} max_nodes={a.max_nodes} energy={a.energy} no_signs={a.no_signs} no_shifts={a.no_shifts}\n")
    summary = {}
    for n, rs in res.items():
        k = sum(r["ok"] for r in rs); st = [r["steps"] for r in rs if r["ok"]]
        summary[n] = dict(success=f"{k}/{len(rs)}", success_pct=round(100 * k / len(rs), 1),
                          ci95=wilson(k, len(rs)), deaths=sum(r["dead"] for r in rs),
                          timeouts=sum(r["timeout"] for r in rs),
                          mean_steps_when_ok=round(math.fsum(st) / len(st), 1) if st else None,
                          hazard_hits_mean=round(math.fsum(r["haz"] for r in rs) / len(rs), 2),
                          ms_per_step=round(math.fsum(r["ms"] for r in rs) / len(rs), 3))
        print(n, summary[n])
    print()
    if "sentience_py" in res:
        paired_tests = {}
        for other in ("plain_astar", "trusting_astar"):
            w, l, p = sign_test([r["ok"] for r in res["sentience_py"]], [r["ok"] for r in res[other]])
            paired_tests[other] = {"sentience_only_wins": w, "sentience_only_losses": l, "exact_sign_test_p": p}
            print(f"sentience vs {other}: sentience-only wins={w} losses={l} exact sign-test p={p:.3f}")
        summary["paired_sign_tests"] = paired_tests
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
