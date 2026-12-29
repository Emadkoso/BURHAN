# Corpus provenance and evaluation
Quranic Arabic Corpus 0.4: https://corpus.quran.com/download/
Copyright (C) 2011 Kais Dukes. Consult the original file's complete notice and
terms before use. The download page states GPL and additional verbatim-copy,
attribution and notice requirements. The project FAQ describes non-commercial
research use: clarify rights before commercial deployment. Do not modify the
source file; retain its complete notice in copies. No corpus data is bundled here.
https://corpus.quran.com/faq.jsp
https://corpus.quran.com/documentation/

The reader accepts a local UTF-8 TSV with LOCATION, FORM, TAG, FEATURES.
Validate against the actual release before relying on compatibility. A SHA-256
and observed counts identify the input; counts do not establish correctness.
Run from repository root:
python -m research.semantic_compiler.corpus_audit /path/to/file --source 'QAC 0.4'

Keep development examples separate from independently annotated evaluation.
Report coverage, abstentions, accuracy on answered cases, and errors by category.
Quranic interpretations may differ; preserve alternatives and provenance.
No claim of full Quran analysis, general language understanding, or theological
validation is made by this prototype.
