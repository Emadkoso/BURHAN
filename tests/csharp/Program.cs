using Sentience.CognitiveAI;

static void Require(bool condition, string message)
{
    if (!condition) throw new InvalidOperationException(message);
}

var provenance = new SemanticMemoryStore();
provenance.Observe("door:west", "state", "unknown", "witness_A",
    SemanticEvidenceKind.UnverifiedClaim, 0.35f, 1);
provenance.Observe("door:west", "state", "open", "world_sensor",
    SemanticEvidenceKind.DirectObservation, 1.0f, 2);
Require(provenance.TryGet("door:west", "state", out var current) && current.Value == "open",
    "stronger direct observation must become current");
Require(provenance.TryGetEntry("door:west", "state", out var entry), "entry must remain available");
Require(entry.History.Count == 1, "previous fact must be retained");
Require(entry.History[0].Value == "unknown" && entry.History[0].SourceId == "witness_A",
    "historical value and source must be preserved");
Require(entry.History[0].IsSuperseded &&
        entry.History[0].SupersededBySourceId == "world_sensor" &&
        entry.History[0].SupersededAtStep == 2,
    "supersession metadata must identify the successor");

var bounded = new SemanticMemoryStore(historyCapacityPerEntry: 2);
bounded.Observe("door:west", "state", "closed", "sensor",
    SemanticEvidenceKind.DirectObservation, 1.0f, 1);
bounded.Observe("door:west", "state", "open", "sensor",
    SemanticEvidenceKind.DirectObservation, 1.0f, 2);
bounded.Observe("door:west", "state", "locked", "sensor",
    SemanticEvidenceKind.DirectObservation, 1.0f, 3);
bounded.Observe("door:west", "state", "ajar", "sensor",
    SemanticEvidenceKind.DirectObservation, 1.0f, 4);
Require(bounded.TryGetEntry("door:west", "state", out var boundedEntry), "bounded entry must exist");
Require(boundedEntry.History.Count == 2 &&
        boundedEntry.History[0].Value == "open" &&
        boundedEntry.History[1].Value == "locked" &&
        boundedEntry.Current.Value == "ajar",
    "history must retain only the newest configured versions");

var conflict = new SemanticMemoryStore();
conflict.Observe("door:west", "state", "open", "sensor_A",
    SemanticEvidenceKind.DirectObservation, 1.0f, 5);
conflict.Observe("door:west", "state", "closed", "sensor_B",
    SemanticEvidenceKind.DirectObservation, 1.0f, 5);
Require(!conflict.TryGet("door:west", "state", out _), "equal-authority independent conflict must abstain");
Require(conflict.TryGetEntry("door:west", "state", out var conflictEntry), "conflicted entry must remain inspectable");
Require(conflictEntry.HasConflict && conflictEntry.History.Count == 0 &&
        !conflictEntry.Current.IsSuperseded,
    "unresolved conflict must not silently supersede current evidence");


var resolvedConflict = new SemanticMemoryStore();
resolvedConflict.Observe("door:east", "state", "open", "witness_A",
    SemanticEvidenceKind.UnverifiedClaim, 0.35f, 1);
resolvedConflict.Observe("door:east", "state", "closed", "witness_B",
    SemanticEvidenceKind.UnverifiedClaim, 0.35f, 2);
Require(resolvedConflict.TryGetEntry("door:east", "state", out var conflictedBeforeResolution) &&
        conflictedBeforeResolution.HasConflict,
    "equal-authority claims must first create an unresolved conflict");
resolvedConflict.Observe("door:east", "state", "open", "world_sensor",
    SemanticEvidenceKind.DirectObservation, 1.0f, 3);
Require(resolvedConflict.TryGet("door:east", "state", out var resolvedCurrent) &&
        resolvedCurrent.Value == "open",
    "strong direct observation must resolve weaker competing claims");
Require(resolvedConflict.TryGetEntry("door:east", "state", out var resolvedEntry) &&
        resolvedEntry.History.Count == 2 &&
        !resolvedEntry.History[0].IsSuperseded &&
        resolvedEntry.History[1].IsSuperseded &&
        resolvedEntry.History[1].SupersededBySourceId == "world_sensor",
    "resolved competing evidence must remain in bounded supersession history");


var persisted = new SemanticMemoryStore(capacity: 32, historyCapacityPerEntry: 4);
persisted.Observe("npc:guard", "mood", "calm", "dialogue_1",
    SemanticEvidenceKind.VerifiedClaim, 0.8f, 10);
persisted.Observe("npc:guard", "mood", "alert", "sensor_1",
    SemanticEvidenceKind.DirectObservation, 1.0f, 11);
var restored = SemanticMemoryStore.FromSnapshot(persisted.CaptureSnapshot());
Require(restored.TryGet("npc:guard", "mood", out var restoredCurrent) &&
        restoredCurrent.Value == "alert",
    "snapshot restore must preserve the active fact");
Require(restored.TryGetEntry("npc:guard", "mood", out var restoredEntry) &&
        restoredEntry.History.Count == 1 &&
        restoredEntry.History[0].Value == "calm" &&
        restoredEntry.History[0].IsSuperseded &&
        restoredEntry.History[0].SupersededBySourceId == "sensor_1",
    "snapshot restore must preserve bounded supersession history");

var persistedConflict = new SemanticMemoryStore();
persistedConflict.Observe("npc:guard", "location", "north", "sensor_A",
    SemanticEvidenceKind.DirectObservation, 1.0f, 12);
persistedConflict.Observe("npc:guard", "location", "south", "sensor_B",
    SemanticEvidenceKind.DirectObservation, 1.0f, 12);
var restoredConflict = SemanticMemoryStore.FromSnapshot(persistedConflict.CaptureSnapshot());
Require(!restoredConflict.TryGet("npc:guard", "location", out _) &&
        restoredConflict.TryGetEntry("npc:guard", "location", out var restoredConflictEntry) &&
        restoredConflictEntry.HasConflict && restoredConflictEntry.CompetingFacts.Count == 1,
    "snapshot restore must preserve unresolved conflict and abstention");

var malformed = persisted.CaptureSnapshot();
malformed.Version = 99;
bool rejectedVersion = false;
try { SemanticMemoryStore.FromSnapshot(malformed); }
catch (ArgumentException) { rejectedVersion = true; }
Require(rejectedVersion, "unknown snapshot versions must be rejected");


var boundedConflict = new SemanticMemoryStore();
boundedConflict.Observe("npc:guard", "intent", "patrol", "sensor_0",
    SemanticEvidenceKind.DirectObservation, 1.0f, 1);
for (int i = 1; i <= SemanticMemoryStore.MaxCompetingFactsPerEntry; i++)
{
    boundedConflict.Observe("npc:guard", "intent", "idle_" + i, "sensor_" + i,
        SemanticEvidenceKind.DirectObservation, 1.0f, i + 1);
}
Require(boundedConflict.TryGetEntry("npc:guard", "intent", out var boundedConflictEntry) &&
        boundedConflictEntry.HasConflict &&
        boundedConflictEntry.CompetingFacts.Count == SemanticMemoryStore.MaxCompetingFactsPerEntry,
    "competing evidence must remain within its fixed per-entry capacity");
bool rejectedOverflow = false;
try
{
    boundedConflict.Observe("npc:guard", "intent", "chase", "sensor_overflow",
        SemanticEvidenceKind.DirectObservation, 1.0f, 100);
}
catch (InvalidOperationException) { rejectedOverflow = true; }
Require(rejectedOverflow &&
        boundedConflict.TryGetEntry("npc:guard", "intent", out var afterOverflow) &&
        afterOverflow.CompetingFacts.Count == SemanticMemoryStore.MaxCompetingFactsPerEntry &&
        afterOverflow.HasConflict && !boundedConflict.TryGet("npc:guard", "intent", out _),
    "overflow must be rejected without losing conflict abstention");

Console.WriteLine("NPC semantic memory lifecycle checks passed (provenance, bounded history and conflict capacity, conflict abstention, snapshot round-trip).");
