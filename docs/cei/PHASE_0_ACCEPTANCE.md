# CEI Phase 0 Acceptance Criteria

Phase 0 is complete only when all of the following are true:

- CEI contracts import on Python 3.9+ using only the standard library.
- Invalid or incomplete contract states are rejected deterministically.
- Task transitions follow the declared graph.
- Terminal tasks cannot be reopened.
- COMPLETED cannot be reached without a matching VERIFIED report and evidence references.
- Existing BURHAN public exports remain available.
- No existing core, memory, provider, or workspace files are modified.
- No API calls or external actions are performed by the package.
- Unit tests pass in the repository's supported Python environment.

Phase 0 does not claim that CEI can yet perform causal inference, simulation, web research, tool execution, or continual learning.
