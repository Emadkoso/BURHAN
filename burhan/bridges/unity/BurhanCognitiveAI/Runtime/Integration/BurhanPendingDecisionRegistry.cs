// Copyright (c) 2026 Emad Koso. All rights reserved. BURHAN proprietary software; use and distribution require a separate written license.

using System;
using System.Collections.Generic;
using System.Threading;
using Burhan.CognitiveAI.Native;

namespace Burhan.CognitiveAI.Integration
{
    public sealed class BurhanPendingDecisionRegistry
    {
        private readonly Dictionary<BurhanDecisionId, BurhanPendingDecision> _pending =
            new Dictionary<BurhanDecisionId, BurhanPendingDecision>();
        private readonly object _gate = new object();

        public int Count
        {
            get
            {
                lock (_gate) { return _pending.Count; }
            }
        }

        public bool RegisterIssued(
            BurhanDecisionId decisionId,
            ulong observationSequence)
        {
            if (decisionId.high == 0 || decisionId.low == 0) return false;
            lock (_gate)
            {
                if (_pending.ContainsKey(decisionId)) return false;
                _pending.Add(decisionId, new BurhanPendingDecision
                {
                    DecisionId = decisionId,
                    State = BurhanPendingDecisionState.Issued,
                    ObservationSequence = observationSequence
                });
                return true;
            }
        }

        public bool TrySetAccepted(BurhanDecisionId decisionId)
        {
            lock (_gate)
            {
                BurhanPendingDecision entry;
                if (!_pending.TryGetValue(decisionId, out entry)) return false;
                if (entry.State != BurhanPendingDecisionState.Issued) return false;
                entry.State = BurhanPendingDecisionState.Accepted;
                return true;
            }
        }

        public bool TrySetCancelRequested(BurhanDecisionId decisionId)
        {
            lock (_gate)
            {
                BurhanPendingDecision entry;
                if (!_pending.TryGetValue(decisionId, out entry)) return false;
                if (entry.State == BurhanPendingDecisionState.Rejected ||
                    entry.State == BurhanPendingDecisionState.Completed ||
                    entry.State == BurhanPendingDecisionState.Interrupted ||
                    entry.State == BurhanPendingDecisionState.Failed ||
                    entry.State == BurhanPendingDecisionState.CancelRequested)
                    return false;
                entry.State = BurhanPendingDecisionState.CancelRequested;
                return true;
            }
        }

        public bool TryResolveTerminal(
            BurhanDecisionId decisionId,
            BurhanAdapterFeedbackStatus status)
        {
            lock (_gate)
            {
                BurhanPendingDecision entry;
                if (!_pending.TryGetValue(decisionId, out entry)) return false;

                switch (status)
                {
                    case BurhanAdapterFeedbackStatus.Rejected:
                        entry.State = BurhanPendingDecisionState.Rejected;
                        break;
                    case BurhanAdapterFeedbackStatus.Completed:
                        entry.State = BurhanPendingDecisionState.Completed;
                        break;
                    case BurhanAdapterFeedbackStatus.Interrupted:
                        entry.State = BurhanPendingDecisionState.Interrupted;
                        break;
                    case BurhanAdapterFeedbackStatus.Failed:
                        entry.State = BurhanPendingDecisionState.Failed;
                        break;
                    default:
                        return false;
                }
                _pending.Remove(decisionId);
                return true;
            }
        }

        public bool TryResolveAccepted(BurhanDecisionId decisionId)
        {
            lock (_gate)
            {
                BurhanPendingDecision entry;
                if (!_pending.TryGetValue(decisionId, out entry)) return false;
                if (entry.State != BurhanPendingDecisionState.Issued &&
                    entry.State != BurhanPendingDecisionState.Accepted)
                    return false;
                entry.State = BurhanPendingDecisionState.Accepted;
                return true;
            }
        }

        public bool Contains(BurhanDecisionId decisionId)
        {
            lock (_gate) { return _pending.ContainsKey(decisionId); }
        }

        public BurhanPendingDecision[] Snapshot()
        {
            lock (_gate)
            {
                var copy = new BurhanPendingDecision[_pending.Count];
                int index = 0;
                foreach (BurhanPendingDecision entry in _pending.Values)
                {
                    copy[index++] = new BurhanPendingDecision
                    {
                        DecisionId = entry.DecisionId,
                        State = entry.State,
                        ObservationSequence = entry.ObservationSequence
                    };
                }
                return copy;
            }
        }

        public BurhanPendingDecision[] ResolveAllForShutdown()
        {
            lock (_gate)
            {
                var unresolved = new BurhanPendingDecision[_pending.Count];
                int index = 0;
                foreach (BurhanPendingDecision entry in _pending.Values)
                {
                    unresolved[index++] = new BurhanPendingDecision
                    {
                        DecisionId = entry.DecisionId,
                        State = entry.State,
                        ObservationSequence = entry.ObservationSequence
                    };
                }
                _pending.Clear();
                return unresolved;
            }
        }
    }
}
