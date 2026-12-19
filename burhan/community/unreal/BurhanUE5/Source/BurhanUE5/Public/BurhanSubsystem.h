#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "burhan_c_api.h"
#include "BurhanSubsystem.generated.h"

UCLASS()
class BURHANUE5_API UBurhanSubsystem : public UTickableWorldSubsystem
{
    GENERATED_BODY()

public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaTime) override;
    virtual TStatId GetStatId() const override;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Crowd")
    bool bUseTimeSlicing = true;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Crowd")
    double MaxFrameBudgetMicroseconds = 1500.0;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Crowd")
    bool bUseCachedFast = true;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BURHAN|Crowd")
    bool bRunAsync = false;

    int32 RegisterAgent(BurhanBrainHandle* Handle);
    void UnregisterAgent(int32 SlotIndex);
    void UpdateObservation(int32 SlotIndex, const BurhanObservationInput& Obs);
    bool GetCommand(int32 SlotIndex, BurhanCommandOutput& OutCmd) const;

private:
    TArray<BurhanBrainHandle*> Handles;
    TArray<BurhanObservationInput> Observations;
    TArray<BurhanCommandOutput> Commands;
    int32 Cursor = 0;
    TFuture<void> ActiveAsyncFuture;
};
