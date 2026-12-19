#include "BurhanUniversalNpcComponent.h"

UBurhanUniversalNpcComponent::UBurhanUniversalNpcComponent()
{
    PrimaryComponentTick.bCanEverTick = false;
}

void UBurhanUniversalNpcComponent::BeginPlay()
{
    Super::BeginPlay();
    EnsureNativeHandle();
}

void UBurhanUniversalNpcComponent::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    DestroyNativeHandle();
    Super::EndPlay(EndPlayReason);
}

bool UBurhanUniversalNpcComponent::EnsureNativeHandle()
{
    if (NativeHandle) return true;

    BurhanBudgetConfig Budget = burhan_default_config();
    Budget.max_nodes_expanded_per_tick = FMath::Max(0, MaxNodesPerTick);
    Budget.lite_mode = bLiteMode ? 1 : 0;
    BurhanAdapterConfig Config{};
    Config.struct_size = sizeof(Config);
    Config.abi_major = BURHAN_ADAPTER_ABI_MAJOR;
    Config.seed = static_cast<uint64>(Seed);
    Config.max_energy = MaxEnergy;
    Config.budget = Budget;

    const BurhanStatus Status = burhan_adapter_create(&Config, &NativeHandle);
    if (Status != BURHAN_STATUS_OK)
    {
        NativeHandle = nullptr;
        if (!bLoggedUnavailable)
        {
            UE_LOG(LogTemp, Warning,
                TEXT("BURHAN adapter unavailable (%d); the owning NPC remains in control."),
                static_cast<int32>(Status));
            bLoggedUnavailable = true;
        }
        return false;
    }
    return true;
}

void UBurhanUniversalNpcComponent::DestroyNativeHandle()
{
    if (NativeHandle)
    {
        burhan_adapter_destroy(&NativeHandle);
    }
}

bool UBurhanUniversalNpcComponent::ObserveAndRequestAction(
    const FBurhanNpcObservation& Observation)
{
    if (Observation.Sequence <= 0 || !FMath::IsFinite(Observation.Energy) ||
        !FMath::IsFinite(Observation.MaxEnergy) || Observation.MaxEnergy <= 0.0f)
    {
        UE_LOG(LogTemp, Warning, TEXT("BURHAN rejected malformed game observation."));
        return false;
    }
    if (!EnsureNativeHandle()) return false;

    NativeCells.SetNumUninitialized(Observation.VisibleCells.Num());
    for (int32 Index = 0; Index < Observation.VisibleCells.Num(); ++Index)
    {
        const FBurhanNpcCell& Source = Observation.VisibleCells[Index];
        BurhanCellInput& Target = NativeCells[Index];
        FMemory::Memzero(&Target, sizeof(Target));
        Target.x = Source.X;
        Target.y = Source.Y;
        Target.tile_type = Source.TileType;
        Target.overlay = Source.Overlay;
        Target.has_sign_claim = Source.bHasSignClaim ? 1 : 0;
        Target.sign_kind = Source.SignKind;
        Target.sign_x = Source.SignX;
        Target.sign_y = Source.SignY;
        Target.sign_source_id = Source.SignSourceId;
        Target.hazard_damage = Source.HazardDamage;
        Target.relay_active = Source.bRelayActive ? 1 : 0;
        Target.gate_open = Source.bGateOpen ? 1 : 0;
    }

    BurhanAdapterObservation Input{};
    Input.struct_size = sizeof(Input);
    Input.abi_major = BURHAN_ADAPTER_ABI_MAJOR;
    Input.observation_sequence = static_cast<uint64>(Observation.Sequence);
    Input.has_caused_by_decision = Observation.bHasCause ? 1 : 0;
    Input.caused_by_decision.high = static_cast<uint64>(Observation.CauseHigh);
    Input.caused_by_decision.low = static_cast<uint64>(Observation.CauseLow);
    Input.world.step = Observation.Step;
    Input.world.pos_x = Observation.Position.X;
    Input.world.pos_y = Observation.Position.Y;
    Input.world.energy = Observation.Energy;
    Input.world.max_energy = Observation.MaxEnergy;
    Input.world.goal_x = Observation.Goal.X;
    Input.world.goal_y = Observation.Goal.Y;
    Input.world.has_goal = Observation.bHasGoal ? 1 : 0;
    Input.world.has_key = Observation.bHasKey ? 1 : 0;
    Input.world.goal_reached = Observation.bGoalReached ? 1 : 0;
    Input.world.last_action_event = Observation.LastActionEvent;
    Input.world.last_damage = Observation.LastDamage;
    Input.world.visible_cell_count = NativeCells.Num();
    Input.world.visible_cells = NativeCells.IsEmpty() ? nullptr : NativeCells.GetData();

    BurhanStatus Status = burhan_adapter_observe(NativeHandle, &Input);
    if (Status != BURHAN_STATUS_OK)
    {
        UE_LOG(LogTemp, Warning, TEXT("BURHAN observation failed (%d)."),
            static_cast<int32>(Status));
        return false;
    }

    BurhanAdapterDecision Decision{};
    Decision.struct_size = sizeof(Decision);
    Decision.abi_major = BURHAN_ADAPTER_ABI_MAJOR;
    Status = burhan_adapter_decide(NativeHandle, &Decision);
    if (Status != BURHAN_STATUS_OK)
    {
        UE_LOG(LogTemp, Warning, TEXT("BURHAN decision failed (%d)."),
            static_cast<int32>(Status));
        return false;
    }

    if (Decision.has_superseded_decision)
    {
        const BurhanStatus CancelStatus = burhan_adapter_request_cancel(
            NativeHandle, Decision.supersedes_decision_id);
        if (CancelStatus == BURHAN_STATUS_OK)
        {
            OnCancelRequested.Broadcast(
                static_cast<int64>(Decision.supersedes_decision_id.high),
                static_cast<int64>(Decision.supersedes_decision_id.low));
        }
        else
        {
            UE_LOG(LogTemp, Warning, TEXT("BURHAN supersession cancel failed (%d)."),
                static_cast<int32>(CancelStatus));
        }
    }

    FBurhanNpcActionRequest Request;
    Request.DecisionHigh = static_cast<int64>(Decision.decision_id.high);
    Request.DecisionLow = static_cast<int64>(Decision.decision_id.low);
    Request.SupersedesHigh = static_cast<int64>(Decision.supersedes_decision_id.high);
    Request.SupersedesLow = static_cast<int64>(Decision.supersedes_decision_id.low);
    Request.bHasSupersededDecision = Decision.has_superseded_decision != 0;
    Request.Action = static_cast<EBurhanNpcAction>(Decision.command.action);
    Request.Target = FIntPoint(Decision.command.target_x, Decision.command.target_y);
    Request.bHasTarget = Decision.command.has_target != 0;
    Request.Confidence = Decision.command.confidence;
    Request.Uncertainty = Decision.command.uncertainty;

    if (OnActionRequested.IsBound())
    {
        OnActionRequested.Broadcast(Request);
    }
    else
    {
        ReportExecutionFeedback(
            Request.DecisionHigh,
            Request.DecisionLow,
            EBurhanExecutionResult::Rejected);
        return false;
    }
    return true;
}

bool UBurhanUniversalNpcComponent::ReportExecutionFeedback(
    int64 DecisionHigh,
    int64 DecisionLow,
    EBurhanExecutionResult Result)
{
    if (!NativeHandle) return false;
    if (static_cast<uint8>(Result) >
        static_cast<uint8>(EBurhanExecutionResult::Failed))
    {
        UE_LOG(LogTemp, Warning, TEXT("BURHAN execution feedback has an invalid result."));
        return false;
    }
    BurhanAdapterFeedback Feedback{};
    Feedback.struct_size = sizeof(Feedback);
    Feedback.abi_major = BURHAN_ADAPTER_ABI_MAJOR;
    Feedback.decision_id.high = static_cast<uint64>(DecisionHigh);
    Feedback.decision_id.low = static_cast<uint64>(DecisionLow);
    Feedback.status = static_cast<uint32>(Result);

    const BurhanStatus Status = burhan_adapter_feedback(NativeHandle, &Feedback);
    if (Status != BURHAN_STATUS_OK)
    {
        UE_LOG(LogTemp, Warning, TEXT("BURHAN execution feedback failed (%d)."),
            static_cast<int32>(Status));
        return false;
    }
    return true;
}

bool UBurhanUniversalNpcComponent::RequestDecisionCancellation(
    int64 DecisionHigh,
    int64 DecisionLow)
{
    if (!NativeHandle) return false;
    BurhanDecisionId Id{};
    Id.high = static_cast<uint64>(DecisionHigh);
    Id.low = static_cast<uint64>(DecisionLow);
    const BurhanStatus Status = burhan_adapter_request_cancel(NativeHandle, Id);
    if (Status != BURHAN_STATUS_OK)
    {
        UE_LOG(LogTemp, Warning, TEXT("BURHAN cancellation request failed (%d)."),
            static_cast<int32>(Status));
        return false;
    }
    OnCancelRequested.Broadcast(DecisionHigh, DecisionLow);
    return true;
}

bool UBurhanUniversalNpcComponent::SaveCognitiveState(TArray<uint8>& OutState) const
{
    OutState.Reset();
    if (!NativeHandle) return false;

    uint64 Required = 0;
    BurhanStatus Status = burhan_adapter_save(NativeHandle, nullptr, 0, &Required);
    if (Status != BURHAN_STATUS_BUFFER_TOO_SMALL || Required == 0 ||
        Required > static_cast<uint64>(MAX_int32))
    {
        UE_LOG(LogTemp, Warning, TEXT("BURHAN save sizing failed (%d)."),
            static_cast<int32>(Status));
        return false;
    }
    OutState.SetNumUninitialized(static_cast<int32>(Required));
    Status = burhan_adapter_save(
        NativeHandle, OutState.GetData(), Required, &Required);
    if (Status != BURHAN_STATUS_OK)
    {
        OutState.Reset();
        UE_LOG(LogTemp, Warning, TEXT("BURHAN state save failed (%d)."),
            static_cast<int32>(Status));
        return false;
    }
    return true;
}

bool UBurhanUniversalNpcComponent::RestoreCognitiveState(const TArray<uint8>& State)
{
    if (State.IsEmpty()) return false;
    BurhanAdapterHandle* Restored = nullptr;
    const BurhanStatus Status = burhan_adapter_load(
        State.GetData(), static_cast<uint64>(State.Num()), &Restored);
    if (Status != BURHAN_STATUS_OK)
    {
        UE_LOG(LogTemp, Warning, TEXT("BURHAN state restore failed (%d)."),
            static_cast<int32>(Status));
        return false;
    }

    DestroyNativeHandle();
    NativeHandle = Restored;
    return true;
}
