# NPC semantic-memory C# checks

`SemanticMemoryStoreHarness.csproj` compiles the production Unity `SemanticMemoryStore.cs` source directly and exercises bounded supersession history, provenance retention, and equal-authority conflict abstention. The harness also verifies that stronger direct evidence preserves the prior current evidence, archives competing claims as superseded, and resolves the conflict without losing provenance. The harness has no external NuGet dependencies.
The repository CI workflow runs this harness on pull requests.
The regression suite distinguishes corroborating evidence for the same value from a genuinely superseded competing value.
The CI job is isolated from the native C ABI and does not alter game runtime behavior.
