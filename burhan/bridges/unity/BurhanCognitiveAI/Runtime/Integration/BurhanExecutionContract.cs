// Copyright (c) 2026 Emad Koso. All rights reserved. BURHAN proprietary software; use and distribution require a separate written license.

using Burhan.CognitiveAI.Native;

namespace Burhan.CognitiveAI.Integration
{
    public enum BurhanPendingDecisionState
    {
        Issued,
        Accepted,
        CancelRequested,
        Rejected,
        Completed,
        Interrupted,
        Failed
    }

    public sealed class BurhanPendingDecision
    {
        public BurhanDecisionId DecisionId;
        public BurhanPendingDecisionState State;
        public ulong ObservationSequence;
    }

    public sealed class BurhanObservationFrame
    {
        public ulong Sequence;
        public BurhanObservationInput World;
        public BurhanCellInput[] Cells;
        public bool HasCause;
        public BurhanDecisionId CausedBy;
    }

    public sealed class BurhanActionRequest
    {
        public BurhanDecisionId DecisionId;
        public byte Action;
        public int TargetX;
        public int TargetY;
        public bool HasTarget;
        public float Confidence;
        public float Uncertainty;
    }

    public interface IBurhanObservationSource
    {
        bool TryCapture(out BurhanObservationFrame frame);
    }

    public interface IBurhanActionExecutor
    {
        BurhanAdapterFeedbackStatus Submit(BurhanActionRequest request);

        bool TryCancel(BurhanDecisionId decisionId);
    }
}
