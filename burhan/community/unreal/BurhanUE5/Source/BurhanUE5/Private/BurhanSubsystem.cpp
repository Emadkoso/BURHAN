#include "BurhanSubsystem.h"
#include "Async/Async.h"

void UBurhanSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    Handles.Reserve(1024);
    Observations.Reserve(1024);
    Commands.Reserve(1024);
}

void UBurhanSubsystem::Deinitialize()
{
    if (ActiveAsyncFuture.IsValid())
    {
        ActiveAsyncFuture.Wait();
    }
    Handles.Empty();
    Observations.Empty();
    Commands.Empty();
    Super::Deinitialize();
}

TStatId UBurhanSubsystem::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(UBurhanSubsystem, STATGROUP_Tickables);
}

int32 UBurhanSubsystem::RegisterAgent(BurhanBrainHandle* Handle)
{
    int32 Idx = Handles.Add(Handle);
    Observations.AddZeroed(1);
    Commands.AddZeroed(1);
    return Idx;
}

void UBurhanSubsystem::UnregisterAgent(int32 SlotIndex)
{
    if (Handles.IsValidIndex(SlotIndex))
    {
        Handles[SlotIndex] = nullptr;
    }
}

void UBurhanSubsystem::UpdateObservation(int32 SlotIndex, const BurhanObservationInput& Obs)
{
    if (Observations.IsValidIndex(SlotIndex))
    {
        Observations[SlotIndex] = Obs;
    }
}

bool UBurhanSubsystem::GetCommand(int32 SlotIndex, BurhanCommandOutput& OutCmd) const
{
    if (!Commands.IsValidIndex(SlotIndex)) return false;
    OutCmd = Commands[SlotIndex];
    return true;
}

void UBurhanSubsystem::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    const int32 Count = Handles.Num();
    if (Count <= 0) return;

    const uint8 FastFlag = bUseCachedFast ? 1 : 0;

    auto ExecuteStep = [this, Count, FastFlag]()
    {
        if (bUseTimeSlicing)
        {
            burhan_brain_step_batch_sliced(
                Handles.GetData(),
                Observations.GetData(),
                Commands.GetData(),
                Count,
                &Cursor,
                MaxFrameBudgetMicroseconds,
                FastFlag
            );
        }
        else
        {
            burhan_brain_step_batch(
                Handles.GetData(),
                Observations.GetData(),
                Commands.GetData(),
                Count,
                FastFlag
            );
        }
    };

    if (bRunAsync)
    {
        if (!ActiveAsyncFuture.IsValid() || ActiveAsyncFuture.IsReady())
        {
            ActiveAsyncFuture = Async(EAsyncExecution::ThreadPool, ExecuteStep);
        }
    }
    else
    {
        ExecuteStep();
    }
}
