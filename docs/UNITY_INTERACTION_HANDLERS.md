# Unity interaction handlers

The Unity demo executor maps the brain's `Interact` action to a configurable
`UnityEvent`. This lets a game connect an NPC decision to an existing gameplay
event without changing SENTIENCE's deterministic decision core.

## Inspector setup

1. Select the GameObject containing `SentienceExistingNpcNavMeshExecutor`.
2. Expand **On Interact** in the Inspector.
3. Add one or more target objects and choose their public methods.
4. Ensure the target method performs the intended game-side interaction.

If no persistent Inspector listener or runtime listener is registered, the
executor rejects `Interact` instead of reporting a no-op as completed.

## Runtime setup

Register a handler during the owning component's active lifetime:

```csharp
using UnityEngine;
using Sentience.Demo;

public sealed class DoorInteractionBinding : MonoBehaviour
{
    [SerializeField] private SentienceExistingNpcNavMeshExecutor executor;
    [SerializeField] private DoorController door;

    private void OnEnable()
    {
        executor.RegisterInteractHandler(OpenDoor);
    }

    private void OnDisable()
    {
        executor.UnregisterInteractHandler(OpenDoor);
    }

    private void OpenDoor()
    {
        door.Open();
    }
}
```

Registration is idempotent for the same delegate instance. Unregistration
returns `false` when the handler was not registered, so repeated cleanup is
safe. Runtime listeners are also removed when the executor is destroyed.
Inspector-persistent listeners are not removed by runtime cleanup.

## Feedback semantics

- No configured listener: `Rejected`.
- Listener invocation returns normally: `Completed`.
- Listener invocation throws: `Failed`.

A `Completed` result means the registered callback returned normally; the
game's callback remains responsible for validating whether the world-state
change actually occurred.

## Validation

The EditMode suite covers runtime registration/unregistration and invalid
handler input. Run the Unity Test Runner with the demo project opened in the
Unity Editor. Portable .NET build checks do not substitute for Unity Editor
compilation or PlayMode validation.
