#include "BurhanBrainComponent.h"

UBurhanBrainComponent::UBurhanBrainComponent()
{
    PrimaryComponentTick.bCanEverTick = false;
}

void UBurhanBrainComponent::BeginPlay()
{
    Super::BeginPlay();
    BurhanBudgetConfig Cfg = burhan_default_config();
    Cfg.max_nodes_expanded_per_tick = MaxNodesPerTick;
    Cfg.lite_mode = bLiteMode ? 1 : 0;
    NativeHandle = burhan_brain_create(static_cast<uint64_t>(Seed), MaxEnergy, &Cfg);
}

void UBurhanBrainComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (NativeHandle)
    {
        burhan_brain_destroy(NativeHandle);
        NativeHandle = nullptr;
    }
    Super::EndPlay(EndPlayReason);
}

void UBurhanBrainComponent::ResetEpisode(float NewMaxEnergy, bool bPreserveSources)
{
    if (NativeHandle)
    {
        burhan_brain_reset_episode(NativeHandle, NewMaxEnergy, bPreserveSources ? 1 : 0);
    }
}

FBurhanCommandResult UBurhanBrainComponent::StepBrain(
    int32 StepIndex,
    FIntPoint Position,
    float Energy,
    FIntPoint ActiveGoal,
    bool bHasGoal,
    bool bHasKey,
    bool bGoalReached
)
{
    FBurhanCommandResult Out;
    if (!NativeHandle) return Out;

    BurhanObservationInput Obs{};
    Obs.step = StepIndex;
    Obs.pos_x = Position.X;
    Obs.pos_y = Position.Y;
    Obs.energy = Energy;
    Obs.max_energy = MaxEnergy;
    Obs.goal_x = ActiveGoal.X;
    Obs.goal_y = ActiveGoal.Y;
    Obs.has_goal = bHasGoal ? 1 : 0;
    Obs.has_key = bHasKey ? 1 : 0;
    Obs.goal_reached = bGoalReached ? 1 : 0;
    Obs.visible_cell_count = ReusableCells.Num();
    Obs.visible_cells = ReusableCells.Num() > 0 ? ReusableCells.GetData() : nullptr;

    BurhanCommandOutput Cmd{};
    if (bUseCachedFast)
    {
        burhan_brain_step_cached_fast(NativeHandle, &Obs, &Cmd);
    }
    else
    {
        burhan_brain_step(NativeHandle, &Obs, &Cmd);
    }

    Out.Action = static_cast<EBurhanAction>(Cmd.action);
    Out.TargetCell = FIntPoint(Cmd.target_x, Cmd.target_y);
    Out.bHasTarget = Cmd.has_target != 0;
    Out.bIsEscapingStuck = Cmd.is_escaping_stuck != 0;
    Out.Confidence = Cmd.confidence;
    Out.Stress = Cmd.stress;
    Out.Uncertainty = Cmd.uncertainty;
    Out.NodesExpanded = Cmd.nodes_expanded;
    return Out;
}
