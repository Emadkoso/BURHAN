# NPC semantic-memory C# checks

`SemanticMemoryStoreHarness.csproj` compiles the production Unity `SemanticMemoryStore.cs` source directly and exercises bounded supersession history, provenance retention, and equal-authority conflict abstention. The harness also verifies that stronger direct evidence preserves both the prior current fact and previously competing claims as superseded history. The harness has no external NuGet dependencies.
The repository CI workflow runs this harness on pull requests.
The regression suite distinguishes corroborating evidence for the same value from a genuinely superseded competing value.
