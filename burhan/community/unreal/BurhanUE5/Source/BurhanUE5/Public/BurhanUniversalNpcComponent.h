#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "burhan_c_api.h"
#include "BurhanUniversalNpcComponent.generated.h"

UENUM(BlueprintType)
enum class EBurhanNpcAction : uint8
{
    MoveN = BURHAN_ACTION_MOVE_N,
    MoveS = BURHAN_ACTION_MOVE_S,
    MoveE = BURHAN_ACTION_MOVE_E,
    MoveW = BURHAN_ACTION_MOVE_W,
    Wait = BURHAN_ACTION_WAIT,
    Interact = BURHAN_ACTION_INTERACT
};

UENUM(BlueprintType)
enum class EBurhanExecutionResult : uint8
{
    Accepted = BURHAN_FEEDBACK_ACCEPTED,
    Rejected = BURHAN_FEEDBACK_REJECTED,
    Completed = BURHAN_FEEDBACK_COMPLETED,
    Interrupted = BURHAN_FEEDBACK_INTERRUPTED,
    Failed = BURHAN_FEEDBACK_FAILED
};

USTRUCT(BlueprintType)
struct FBurhanNpcCell
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    int32 X = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    int32 Y = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    uint8 TileType = BURHAN_TILE_EMPTY;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    uint8 Overlay = BURHAN_OVERLAY_NONE;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    bool bHasSignClaim = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    uint8 SignKind = BURHAN_TILE_UNKNOWN;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    int32 SignX = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    int32 SignY = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    int32 SignSourceId = -1;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    float HazardDamage = 0.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    bool bRelayActive = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    bool bGateOpen = false;
};

USTRUCT(BlueprintType)
struct FBurhanNpcObservation
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    int64 Sequence = 1;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    int32 Step = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    FIntPoint Position = FIntPoint::ZeroValue;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    float Energy = 100.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    float MaxEnergy = 100.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    FIntPoint Goal = FIntPoint::ZeroValue;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    bool bHasGoal = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    bool bHasKey = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    bool bGoalReached = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    uint8 LastActionEvent = BURHAN_EVENT_NONE;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    float LastDamage = 0.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    TArray<FBurhanNpcCell> VisibleCells;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    bool bHasCause = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    int64 CauseHigh = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN")
    int64 CauseLow = 0;
};

USTRUCT(BlueprintType)
struct FBurhanNpcActionRequest
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    int64 DecisionHigh = 0;
    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    int64 DecisionLow = 0;
    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    int64 SupersedesHigh = 0;
    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    int64 SupersedesLow = 0;
    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    bool bHasSupersededDecision = false;
    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    EBurhanNpcAction Action = EBurhanNpcAction::Wait;
    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    FIntPoint Target = FIntPoint::ZeroValue;
    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    bool bHasTarget = false;
    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    float Confidence = 0.0f;
    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    float Uncertainty = 1.0f;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(
    FBurhanActionRequested, const FBurhanNpcActionRequest&, Request);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(
    FBurhanCancelRequested, int64, DecisionHigh, int64, DecisionLow);

UCLASS(ClassGroup=(AI), meta=(BlueprintSpawnableComponent))
class BURHANUE5_API UBurhanUniversalNpcComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UBurhanUniversalNpcComponent();

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Config")
    int64 Seed = 42;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Config")
    float MaxEnergy = 100.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Config")
    bool bLiteMode = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Config")
    int32 MaxNodesPerTick = 200;

    UPROPERTY(BlueprintAssignable, Category = "BURHAN|Execution")
    FBurhanActionRequested OnActionRequested;
    UPROPERTY(BlueprintAssignable, Category = "BURHAN|Execution")
    FBurhanCancelRequested OnCancelRequested;

    UFUNCTION(BlueprintCallable, Category = "BURHAN")
    bool ObserveAndRequestAction(const FBurhanNpcObservation& Observation);

    UFUNCTION(BlueprintCallable, Category = "BURHAN|Execution")
    bool ReportExecutionFeedback(
        int64 DecisionHigh,
        int64 DecisionLow,
        EBurhanExecutionResult Result);

    UFUNCTION(BlueprintCallable, Category = "BURHAN|Execution")
    bool RequestDecisionCancellation(int64 DecisionHigh, int64 DecisionLow);

    UFUNCTION(BlueprintCallable, Category = "BURHAN|Persistence")
    bool SaveCognitiveState(TArray<uint8>& OutState) const;

    UFUNCTION(BlueprintCallable, Category = "BURHAN|Persistence")
    bool RestoreCognitiveState(const TArray<uint8>& State);

    UFUNCTION(BlueprintPure, Category = "BURHAN")
    bool IsCognitiveLayerAvailable() const { return NativeHandle != nullptr; }

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    BurhanAdapterHandle* NativeHandle = nullptr;
    TArray<BurhanCellInput> NativeCells;
    bool bLoggedUnavailable = false;

    bool EnsureNativeHandle();
    void DestroyNativeHandle();
};
