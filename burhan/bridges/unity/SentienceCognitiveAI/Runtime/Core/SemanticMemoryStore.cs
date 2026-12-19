// Copyright (c) 2026 Emad Koso. All rights reserved. SENTIENCE proprietary software; use and distribution require a separate written license.

using System;
using System.Collections.Generic;
using System.Globalization;

namespace Sentience.CognitiveAI
{
    public enum SemanticEvidenceKind
    {
        Inference = 0,
        UnverifiedClaim = 1,
        VerifiedClaim = 2,
        DirectObservation = 3
    }

    public sealed class SemanticFact
    {
        public string EntityId { get; internal set; }
        public string Predicate { get; internal set; }
        public string Value { get; internal set; }
        public string SourceId { get; internal set; }
        public SemanticEvidenceKind EvidenceKind { get; internal set; }
        public float Confidence { get; internal set; }
        public int FirstSeenStep { get; internal set; }
        public int LastSeenStep { get; internal set; }
        public bool IsSuperseded { get; internal set; }
        public string SupersededBySourceId { get; internal set; }
        public int? SupersededAtStep { get; internal set; }
    }

    public sealed class SemanticMemoryEntry
    {
        private readonly List<SemanticFact> _history = new List<SemanticFact>();

        public SemanticFact Current { get; internal set; }
        public bool HasConflict { get; internal set; }
        public int ConflictCount { get; internal set; }
        public IReadOnlyList<SemanticFact> History => _history.AsReadOnly();
        internal readonly List<SemanticFact> CompetingFacts = new List<SemanticFact>();

        internal void ArchiveCurrent(int historyCapacity, string successorSourceId, int step)
        {
            ArchiveFact(Current, historyCapacity, successorSourceId, step);
        }

        internal void ArchiveEvidence(SemanticFact fact, int historyCapacity)
        {
            if (fact == null || historyCapacity <= 0) return;
            _history.Add(fact);
            while (_history.Count > historyCapacity)
                _history.RemoveAt(0);
        }

        internal void ArchiveFact(SemanticFact fact, int historyCapacity, string successorSourceId, int step)
        {
            if (fact == null || historyCapacity <= 0) return;
            fact.IsSuperseded = true;
            fact.SupersededBySourceId = successorSourceId;
            fact.SupersededAtStep = step;
            ArchiveEvidence(fact, historyCapacity);
        }
    }

    // Plain public-field DTOs are compatible with Unity JsonUtility.
    [Serializable]
    public sealed class SemanticMemoryStoreSnapshot
    {
        public int Version = 1;
        public int Capacity;
        public int HistoryCapacityPerEntry;
        public SemanticMemoryEntrySnapshot[] Entries = Array.Empty<SemanticMemoryEntrySnapshot>();
    }

    [Serializable]
    public sealed class SemanticMemoryEntrySnapshot
    {
        public SemanticFactSnapshot Current;
        public SemanticFactSnapshot[] History = Array.Empty<SemanticFactSnapshot>();
        public SemanticFactSnapshot[] CompetingFacts = Array.Empty<SemanticFactSnapshot>();
        public bool HasConflict;
        public int ConflictCount;
    }

    [Serializable]
    public sealed class SemanticFactSnapshot
    {
        public string EntityId;
        public string Predicate;
        public string Value;
        public string SourceId;
        public int EvidenceKind;
        public float Confidence;
        public int FirstSeenStep;
        public int LastSeenStep;
        public bool IsSuperseded;
        public string SupersededBySourceId;
        public int SupersededAtStep;
        public bool HasSupersededAtStep;
    }

    /// <summary>
    /// Bounded, deterministic, structured semantic facts for the real-time NPC core.
    /// This intentionally uses no embedding model, network call, or external dependency.
    /// </summary>
    public sealed class SemanticMemoryStore
    {
        // Hard ceiling prevents untrusted or noisy sources from growing one key without bound.
        public const int MaxCompetingFactsPerEntry = 32;

        private readonly Dictionary<string, SemanticMemoryEntry> _entries =
            new Dictionary<string, SemanticMemoryEntry>(StringComparer.Ordinal);

        public int Capacity { get; }
        public int HistoryCapacityPerEntry { get; }
        public int Count => _entries.Count;
        public int ConflictCount
        {
            get
            {
                int count = 0;
                foreach (var entry in _entries.Values)
                    if (entry.HasConflict) count++;
                return count;
            }
        }

        public SemanticMemoryStore(int capacity = 10000, int historyCapacityPerEntry = 8)
        {
            Capacity = Math.Max(1, capacity);
            HistoryCapacityPerEntry = Math.Max(0, historyCapacityPerEntry);
        }

        public void Observe(
            string entityId,
            string predicate,
            string value,
            string sourceId,
            SemanticEvidenceKind evidenceKind,
            float confidence,
            int step)
        {
            if (string.IsNullOrWhiteSpace(entityId))
                throw new ArgumentException("entityId must be non-empty.", nameof(entityId));
            if (string.IsNullOrWhiteSpace(predicate))
                throw new ArgumentException("predicate must be non-empty.", nameof(predicate));
            if (value == null)
                throw new ArgumentNullException(nameof(value));
            if (string.IsNullOrWhiteSpace(sourceId))
                throw new ArgumentException("sourceId must be non-empty.", nameof(sourceId));
            if (float.IsNaN(confidence) || float.IsInfinity(confidence) ||
                confidence < 0f || confidence > 1f)
                throw new ArgumentOutOfRangeException(nameof(confidence));

            string key = MakeKey(entityId, predicate);
            var incoming = new SemanticFact
            {
                EntityId = entityId,
                Predicate = predicate,
                Value = value,
                SourceId = sourceId,
                EvidenceKind = evidenceKind,
                Confidence = confidence,
                FirstSeenStep = step,
                LastSeenStep = step
            };

            if (!_entries.TryGetValue(key, out var entry))
            {
                entry = new SemanticMemoryEntry { Current = incoming };
                _entries[key] = entry;
                EnforceCapacity();
                return;
            }

            if (string.Equals(entry.Current.Value, value, StringComparison.Ordinal))
            {
                if (CompareAuthority(incoming, entry.Current) >= 0)
                {
                    incoming.FirstSeenStep = entry.Current.FirstSeenStep;
                    // The value is corroborated, not superseded. Retain the prior
                    // evidence record without marking the still-valid value obsolete.
                    entry.ArchiveEvidence(entry.Current, HistoryCapacityPerEntry);
                    entry.Current = incoming;
                }
                else
                {
                    entry.Current.LastSeenStep = Math.Max(entry.Current.LastSeenStep, step);
                }

                // A repeated corroboration of the current value resolves a tie only
                // when it carries strictly stronger evidence than every challenger.
                bool strongerThanAll = true;
                foreach (var competing in entry.CompetingFacts)
                {
                    if (CompareAuthority(incoming, competing) <= 0)
                    {
                        strongerThanAll = false;
                        break;
                    }
                }
                if (strongerThanAll)
                {
                    foreach (var competing in entry.CompetingFacts)
                        entry.ArchiveFact(competing, HistoryCapacityPerEntry, incoming.SourceId, step);
                    entry.CompetingFacts.Clear();
                    entry.HasConflict = false;
                }
                return;
            }

            int comparison = CompareAuthority(incoming, entry.Current);
            if (comparison > 0)
            {
                incoming.FirstSeenStep = entry.Current.FirstSeenStep;
                entry.ArchiveCurrent(HistoryCapacityPerEntry, incoming.SourceId, step);
                foreach (var competing in entry.CompetingFacts)
                    entry.ArchiveFact(competing, HistoryCapacityPerEntry, incoming.SourceId, step);
                entry.Current = incoming;
                entry.CompetingFacts.Clear();
                entry.HasConflict = false;
                return;
            }

            if (comparison < 0)
            {
                AddCompeting(entry, incoming);
                return;
            }

            AddCompeting(entry, incoming);
            entry.HasConflict = true;
        }

        public bool TryGet(string entityId, string predicate, out SemanticFact fact)
        {
            fact = null;
            if (string.IsNullOrWhiteSpace(entityId) || string.IsNullOrWhiteSpace(predicate))
                return false;
            if (!_entries.TryGetValue(MakeKey(entityId, predicate), out var entry) ||
                entry.HasConflict)
                return false;
            fact = entry.Current;
            return fact != null;
        }

        public bool TryGetEntry(string entityId, string predicate, out SemanticMemoryEntry entry)
        {
            entry = null;
            if (string.IsNullOrWhiteSpace(entityId) || string.IsNullOrWhiteSpace(predicate))
                return false;
            return _entries.TryGetValue(MakeKey(entityId, predicate), out entry);
        }

        public static string CellEntityId(int x, int y)
        {
            return "cell:" + x.ToString(CultureInfo.InvariantCulture) + ":" +
                   y.ToString(CultureInfo.InvariantCulture);
        }

        /// <summary>Capture all bounded semantic memory for host-owned durable storage.</summary>
        public SemanticMemoryStoreSnapshot CaptureSnapshot()
        {
            var snapshot = new SemanticMemoryStoreSnapshot
            {
                Version = 1, Capacity = Capacity,
                HistoryCapacityPerEntry = HistoryCapacityPerEntry,
                Entries = new SemanticMemoryEntrySnapshot[_entries.Count]
            };
            int index = 0;
            foreach (var pair in _entries)
            {
                var entry = pair.Value;
                var item = new SemanticMemoryEntrySnapshot
                {
                    Current = ToSnapshot(entry.Current),
                    HasConflict = entry.HasConflict,
                    ConflictCount = entry.ConflictCount,
                    History = new SemanticFactSnapshot[entry.History.Count],
                    CompetingFacts = new SemanticFactSnapshot[entry.CompetingFacts.Count]
                };
                for (int i = 0; i < entry.History.Count; i++) item.History[i] = ToSnapshot(entry.History[i]);
                for (int i = 0; i < entry.CompetingFacts.Count; i++) item.CompetingFacts[i] = ToSnapshot(entry.CompetingFacts[i]);
                snapshot.Entries[index++] = item;
            }
            return snapshot;
        }

        /// <summary>Restore a captured snapshot; malformed evidence is rejected.</summary>
        public static SemanticMemoryStore FromSnapshot(SemanticMemoryStoreSnapshot snapshot)
        {
            if (snapshot == null) throw new ArgumentNullException(nameof(snapshot));
            if (snapshot.Version != 1 || snapshot.Capacity < 1 ||
                snapshot.HistoryCapacityPerEntry < 0 || snapshot.Entries == null ||
                snapshot.Entries.Length > snapshot.Capacity)
                throw new ArgumentException("Invalid semantic-memory snapshot.", nameof(snapshot));

            var store = new SemanticMemoryStore(snapshot.Capacity, snapshot.HistoryCapacityPerEntry);
            foreach (var item in snapshot.Entries)
            {
                if (item == null || item.Current == null || item.History == null ||
                    item.CompetingFacts == null || item.History.Length > snapshot.HistoryCapacityPerEntry)
                    throw new ArgumentException("Malformed semantic-memory entry.", nameof(snapshot));
                var current = FromSnapshot(item.Current);
                string key = MakeKey(current.EntityId, current.Predicate);
                if (store._entries.ContainsKey(key))
                    throw new ArgumentException("Duplicate semantic-memory key.", nameof(snapshot));
                var entry = new SemanticMemoryEntry
                {
                    Current = current, HasConflict = item.HasConflict,
                    ConflictCount = item.ConflictCount
                };
                foreach (var fact in item.History) entry.ArchiveEvidence(FromSnapshot(fact), snapshot.HistoryCapacityPerEntry);
                foreach (var fact in item.CompetingFacts) entry.CompetingFacts.Add(FromSnapshot(fact));
                if (entry.CompetingFacts.Count > MaxCompetingFactsPerEntry ||
                    entry.HasConflict != (entry.CompetingFacts.Count > 0) || entry.ConflictCount < 0)
                    throw new ArgumentException("Inconsistent conflict metadata.", nameof(snapshot));
                store._entries.Add(key, entry);
            }
            return store;
        }

        private static SemanticFactSnapshot ToSnapshot(SemanticFact fact)
        {
            if (fact == null) return null;
            return new SemanticFactSnapshot
            {
                EntityId = fact.EntityId, Predicate = fact.Predicate, Value = fact.Value,
                SourceId = fact.SourceId, EvidenceKind = (int)fact.EvidenceKind,
                Confidence = fact.Confidence, FirstSeenStep = fact.FirstSeenStep,
                LastSeenStep = fact.LastSeenStep, IsSuperseded = fact.IsSuperseded,
                SupersededBySourceId = fact.SupersededBySourceId,
                SupersededAtStep = fact.SupersededAtStep.GetValueOrDefault(),
                HasSupersededAtStep = fact.SupersededAtStep.HasValue
            };
        }

        private static SemanticFact FromSnapshot(SemanticFactSnapshot fact)
        {
            if (fact == null || string.IsNullOrWhiteSpace(fact.EntityId) ||
                string.IsNullOrWhiteSpace(fact.Predicate) || fact.Value == null ||
                string.IsNullOrWhiteSpace(fact.SourceId) || fact.EvidenceKind < 0 ||
                fact.EvidenceKind > (int)SemanticEvidenceKind.DirectObservation ||
                float.IsNaN(fact.Confidence) || float.IsInfinity(fact.Confidence) ||
                fact.Confidence < 0f || fact.Confidence > 1f ||
                fact.LastSeenStep < fact.FirstSeenStep)
                throw new ArgumentException("Malformed semantic fact in snapshot.");
            return new SemanticFact
            {
                EntityId = fact.EntityId, Predicate = fact.Predicate, Value = fact.Value,
                SourceId = fact.SourceId, EvidenceKind = (SemanticEvidenceKind)fact.EvidenceKind,
                Confidence = fact.Confidence, FirstSeenStep = fact.FirstSeenStep,
                LastSeenStep = fact.LastSeenStep, IsSuperseded = fact.IsSuperseded,
                SupersededBySourceId = fact.SupersededBySourceId,
                SupersededAtStep = fact.HasSupersededAtStep ? (int?)fact.SupersededAtStep : null
            };
        }

        public void Clear()
        {
            _entries.Clear();
        }

        private static int CompareAuthority(SemanticFact left, SemanticFact right)
        {
            int kind = ((int)left.EvidenceKind).CompareTo((int)right.EvidenceKind);
            if (kind != 0) return kind;

            int confidence = left.Confidence.CompareTo(right.Confidence);
            if (confidence != 0) return confidence;

            // Newer evidence from the same source supersedes that source's older
            // observation; equal-authority independent sources remain a conflict.
            if (string.Equals(left.SourceId, right.SourceId, StringComparison.Ordinal))
                return left.LastSeenStep.CompareTo(right.LastSeenStep);
            return 0;
        }

        private static void AddCompeting(SemanticMemoryEntry entry, SemanticFact fact)
        {
            for (int i = 0; i < entry.CompetingFacts.Count; i++)
            {
                var existing = entry.CompetingFacts[i];
                if (string.Equals(existing.Value, fact.Value, StringComparison.Ordinal) &&
                    string.Equals(existing.SourceId, fact.SourceId, StringComparison.Ordinal))
                {
                    existing.LastSeenStep = Math.Max(existing.LastSeenStep, fact.LastSeenStep);
                    if (fact.Confidence >= existing.Confidence)
                    {
                        existing.Confidence = fact.Confidence;
                        existing.EvidenceKind = fact.EvidenceKind;
                    }
                    return;
                }
            }
            if (entry.CompetingFacts.Count >= MaxCompetingFactsPerEntry)
                throw new InvalidOperationException(
                    "Semantic-memory competing-fact capacity reached; refusing additional conflicting evidence.");
            entry.CompetingFacts.Add(fact);
            entry.ConflictCount++;
        }

        private void EnforceCapacity()
        {
            while (_entries.Count > Capacity)
            {
                string oldestKey = null;
                int oldestStep = int.MaxValue;
                foreach (var pair in _entries)
                {
                    int step = pair.Value.Current.LastSeenStep;
                    if (oldestKey == null || step < oldestStep ||
                        (step == oldestStep && string.CompareOrdinal(pair.Key, oldestKey) < 0))
                    {
                        oldestKey = pair.Key;
                        oldestStep = step;
                    }
                }
                if (oldestKey == null) break;
                _entries.Remove(oldestKey);
            }
        }

        private static string MakeKey(string entityId, string predicate)
        {
            return entityId.Length.ToString(CultureInfo.InvariantCulture) + ":" +
                   entityId + predicate.Length.ToString(CultureInfo.InvariantCulture) + ":" +
                   predicate;
        }
    }
}
