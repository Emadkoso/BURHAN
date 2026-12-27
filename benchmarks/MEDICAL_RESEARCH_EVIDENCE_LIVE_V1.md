# Live Gemini synthetic biomedical research evidence audit v1

This is a fictional biomedical research evidence-appraisal benchmark, not a
clinical decision-support system. No patient data, diagnosis, triage, treatment,
or clinical use is included or permitted.

Gemini receives fictional evidence packets and proposed research claims.
BURHAN Warrant v1 independently checks the claim's declared relation and scope
against host-sealed source metadata. The report compares Gemini, BURHAN, and
the host fixture reference.

The benchmark measures scope/relation overreach, unverified sources, ambiguous
evidence linkage, and preservation of a contested upstream state. It does not
measure general clinical reasoning or prove that BURHAN can identify arbitrary
medical errors in free-form clinical decisions.

## Run locally

Activate the repository virtual environment and set the key only in your local
shell. The key is never printed or stored by the script.

    export GEMINI_API_KEY='YOUR_KEY'
    python -m benchmarks.medical_research_evidence_live --model gemini-3.5-flash-lite

Default report: /tmp/burhan-medical-research-live-v1.json
Six fictional cases are sent sequentially through Google's OpenAI-compatible
Gemini endpoint. No external action is executed.
