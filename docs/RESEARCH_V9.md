# BURHAN V9: autonomous concept discovery (prototype)

A bounded experiment in learning internal symbols from interaction, without a
text corpus or language model. The simulator exposes integer sensor readings
and two actions; the learner does not inspect its transition formula.

The learner proposes partitions of observed values, learns a symbolic transition
table, and selects a partition using validation error plus a complexity penalty.
The final test is separate from selection. Run:
`python -m unittest discover -s tests -p 'test_research_v9.py' -v`
and `python -m benchmarks.research_v9` from the repository root.

Limitations: the world, action interface, grammar template and search space are
hand-designed. The symbols are learned partitions, not natural-language words.
No general language acquisition, autonomous code rewriting, causal discovery,
or real-world understanding is established. The benchmark repeats seeds in the
same environment, not unseen worlds. No production components are changed.

Conceptual inspiration: observation, verification, and withholding unsupported
claims. This is a design analogy, not a scientific proof from scripture.
