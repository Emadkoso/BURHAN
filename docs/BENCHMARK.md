# Benchmark Methodology

## ملخص بالعربية

تشرح هذه الصفحة منهجية قياس الأداء والسيناريوهات والمقاييس وحدود تفسير النتائج. الأرقام وصفية لبيئة الاختبار ولا تمثل ضمانًا للأداء على أجهزة أخرى.

- **Environments**: 8 GridWorld scenarios (`grid_unknown`, `deception`, `dynamic_rules`, `energy_starvation`, `delayed_consequences`, `goal_switching`, `multi_npc`, `scale_200npc`) expanded into 12 experiments.
- **Baselines**: 7 systems (`random`, `reactive`, `fsm`, `behavior_tree`, `astar_oracle`, `astar_belief_only`, `sentience_full`).
- **Fairness Constraints**: Identical seeds `[0..39]`, `max_steps=500`, `vision_radius=3`, `max_nodes_expanded_per_tick=200` (except `astar_oracle` which serves as an unfair full-map upper bound).
- **Statistics**: 95% Paired Bootstrap CI (10,000 iterations), Paired Bootstrap p-value, Wilcoxon Signed-Rank Test, Cohen's d, and Holm-Bonferroni correction.
- **Results**: See `results/REPORT.md`, `results/benchmark_results.csv`, `results/benchmark_results.json`, and `results/figures/`.


### A* belief-only comparison (Spy navigation)
The fixture now includes a paired A* + belief-only baseline. It receives the same
per-seed observation stream and uses the repository's production BeliefStore and
Navigator, but does not calibrate source reliability or detect deception. This is
the fair partially-observed A* comparator. The oracle A* baseline has hidden-map
access and is an upper bound only, not a fair comparator.
