#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "burhan_c_api.h"
#include "BurhanBrainComponent.generated.h"

UENUM(BlueprintType)
enum class EBurhanAction : uint8
{
    MoveN    = 0,
    MoveS    = 1,
    MoveE    = 2,
    MoveW    = 3,
    Wait     = 4,
    Interact = 5
};

USTRUCT(BlueprintType)
struct FBurhanCommandResult
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    EBurhanAction Action = EBurhanAction::Wait;

    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    FIntPoint TargetCell = FIntPoint::ZeroValue;

    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    bool bHasTarget = false;

    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    bool bIsEscapingStuck = false;

    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    float Confidence = 0.7f;

    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    float Stress = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    float Uncertainty = 0.5f;

    UPROPERTY(BlueprintReadOnly, Category = "BURHAN")
    int32 NodesExpanded = 0;
};

UCLASS(ClassGroup=(AI), meta=(BlueprintSpawnableComponent))
class BURHANUE5_API UBurhanBrainComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UBurhanBrainComponent();

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Config")
    int64 Seed = 42;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Config")
    float MaxEnergy = 100.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Config")
    bool bLiteMode = false;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Config")
    bool bUseCachedFast = true;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Config")
    int32 MaxNodesPerTick = 200;

    UFUNCTION(BlueprintCallable, Category = "BURHAN")
    FBurhanCommandResult StepBrain(
        int32 StepIndex,
        FIntPoint Position,
        float Energy,
        FIntPoint ActiveGoal,
        bool bHasGoal,
        bool bHasKey,
        bool bGoalReached
    );

    UFUNCTION(BlueprintCallable, Category = "BURHAN")
    void ResetEpisode(float NewMaxEnergy = 100.0f, bool bPreserveSources = true);

    BurhanBrainHandle* GetNativeHandle() const { return NativeHandle; }

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    BurhanBrainHandle* NativeHandle = nullptr;
    TArray<BurhanCellInput> ReusableCells;
};
