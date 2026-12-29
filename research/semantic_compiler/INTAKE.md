# Automatic line intake (experimental)

`audit_text(text, Scope("document", "age"))` in `document_intake.py` accepts one comparison per line. Bare positive asserted age comparisons are treated as premises; a trailing Arabic or ASCII question mark marks a query. A leading "هل " is removed for query parsing. Other lines are unassigned, not verified or silently treated as facts. The caller must ensure all lines share the same age context. Questions may use all premises in the document, including later lines. This is not a general document reader, PDF extractor, or truth verifier.

Each returned entry retains original character offsets, line number, role, status and evidence IDs. Evidence IDs refer to premise lines. SUPPORTED and REFUTED are relative to supplied premises; INCONSISTENT indicates a strict-order cycle; UNKNOWN is not a negative finding. No negated, attributed or possible claim is automatically admitted as a premise. Unknown text is not certified.

Run from repository root:
```sh
python -m unittest discover -s research/semantic_compiler -t . -v
python -m research.semantic_compiler.intake_benchmark
```

The eight authored benchmark cases are regression tests, not blind evaluation. Automatic intake remains limited to the existing age-comparison grammar; no claim of general Arabic understanding or integration with the decision gate is made.
