#include "burhan_c_api.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <process.h>
typedef HANDLE burhan_test_thread;
typedef struct BurhanTestThreadStart {
    void *(*fn)(void *);
    void *arg;
} BurhanTestThreadStart;
static unsigned __stdcall burhan_test_thread_trampoline(void *raw) {
    BurhanTestThreadStart *start = (BurhanTestThreadStart *)raw;
    start->fn(start->arg);
    return 0;
}
/* Returns 0 on success, like pthread_create. */
static int burhan_test_thread_create(burhan_test_thread *thread,
                                        BurhanTestThreadStart *start) {
    uintptr_t handle = _beginthreadex(NULL, 0, burhan_test_thread_trampoline, start, 0, NULL);
    if (handle == 0) {
        return 1;
    }
    *thread = (HANDLE)handle;
    return 0;
}
static int burhan_test_thread_join(burhan_test_thread thread) {
    DWORD wait = WaitForSingleObject(thread, INFINITE);
    CloseHandle(thread);
    return wait == WAIT_OBJECT_0 ? 0 : 1;
}
#else
#include <pthread.h>
typedef pthread_t burhan_test_thread;
typedef struct BurhanTestThreadStart {
    void *(*fn)(void *);
    void *arg;
} BurhanTestThreadStart;
static int burhan_test_thread_create(burhan_test_thread *thread,
                                        BurhanTestThreadStart *start) {
    return pthread_create(thread, NULL, start->fn, start->arg);
}
static int burhan_test_thread_join(burhan_test_thread thread) {
    return pthread_join(thread, NULL);
}
#endif

#define CHECK(condition)                                                        \
    do {                                                                        \
        if (!(condition)) {                                                     \
            fprintf(stderr, "check failed at %s:%d: %s\n", __FILE__, __LINE__, \
                    #condition);                                                \
            return 1;                                                           \
        }                                                                       \
    } while (0)

static BurhanAdapterConfig make_config(void) {
    BurhanAdapterConfig config;
    memset(&config, 0, sizeof(config));
    config.struct_size = (uint32_t)sizeof(config);
    config.abi_major = BURHAN_ADAPTER_ABI_MAJOR;
    config.seed = 13;
    config.max_energy = 100.0f;
    config.budget = burhan_default_config();
    return config;
}

static BurhanAdapterObservation make_observation(uint64_t sequence) {
    BurhanAdapterObservation observation;
    memset(&observation, 0, sizeof(observation));
    observation.struct_size = (uint32_t)sizeof(observation);
    observation.abi_major = BURHAN_ADAPTER_ABI_MAJOR;
    observation.observation_sequence = sequence;
    observation.world.step = (int32_t)sequence;
    observation.world.pos_x = 0;
    observation.world.pos_y = 0;
    observation.world.energy = 100.0f;
    observation.world.max_energy = 100.0f;
    return observation;
}

static BurhanAdapterDecision make_decision_output(void) {
    BurhanAdapterDecision output;
    memset(&output, 0, sizeof(output));
    output.struct_size = (uint32_t)sizeof(output);
    output.abi_major = BURHAN_ADAPTER_ABI_MAJOR;
    return output;
}

static BurhanAdapterFeedback make_feedback(
    BurhanDecisionId id,
    uint32_t status
) {
    BurhanAdapterFeedback feedback;
    memset(&feedback, 0, sizeof(feedback));
    feedback.struct_size = (uint32_t)sizeof(feedback);
    feedback.abi_major = BURHAN_ADAPTER_ABI_MAJOR;
    feedback.decision_id = id;
    feedback.status = status;
    return feedback;
}

static int test_lifecycle_and_feedback(void) {
    BurhanAdapterConfig config = make_config();
    BurhanAdapterHandle *handle = NULL;
    BurhanAdapterConfig invalid_config = config;
    invalid_config.abi_major += 1;
    CHECK(burhan_adapter_create(&invalid_config, &handle) ==
          BURHAN_STATUS_ABI_MISMATCH);
    CHECK(handle == NULL);
    invalid_config = config;
    invalid_config.struct_size = 1;
    CHECK(burhan_adapter_create(&invalid_config, &handle) ==
          BURHAN_STATUS_STRUCT_TOO_SMALL);
    CHECK(handle == NULL);
    CHECK(burhan_adapter_create(&config, &handle) == BURHAN_STATUS_OK);
    CHECK(handle != NULL);

    BurhanAdapterDecision decision = make_decision_output();
    CHECK(burhan_adapter_decide(handle, &decision) == BURHAN_STATUS_INVALID_STATE);

    BurhanAdapterObservation first = make_observation(1);
    first.abi_major += 1;
    CHECK(burhan_adapter_observe(handle, &first) == BURHAN_STATUS_ABI_MISMATCH);
    first = make_observation(1);
    first.struct_size = 1;
    CHECK(burhan_adapter_observe(handle, &first) ==
          BURHAN_STATUS_STRUCT_TOO_SMALL);
    first = make_observation(1);
    first.world.energy = NAN;
    CHECK(burhan_adapter_observe(handle, &first) == BURHAN_STATUS_INVALID_ARGUMENT);

    first = make_observation(1);
    CHECK(burhan_adapter_observe(handle, &first) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_observe(handle, &first) == BURHAN_STATUS_STALE_OBSERVATION);
    CHECK(burhan_adapter_decide(handle, &decision) == BURHAN_STATUS_OK);
    CHECK(decision.decision_id.high != 0 && decision.decision_id.low != 0);

    BurhanAdapterFeedback feedback = make_feedback(
        decision.decision_id, BURHAN_FEEDBACK_ACCEPTED);
    CHECK(burhan_adapter_feedback(handle, &feedback) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_feedback(handle, &feedback) ==
          BURHAN_STATUS_DUPLICATE_FEEDBACK);

    BurhanAdapterObservation second = make_observation(2);
    second.has_caused_by_decision = 1;
    second.caused_by_decision = decision.decision_id;
    CHECK(burhan_adapter_observe(handle, &second) == BURHAN_STATUS_OK);

    BurhanAdapterDecision replacement = make_decision_output();
    CHECK(burhan_adapter_decide(handle, &replacement) == BURHAN_STATUS_OK);
    CHECK(replacement.has_superseded_decision == 1);
    CHECK(replacement.supersedes_decision_id.high == decision.decision_id.high);
    CHECK(replacement.supersedes_decision_id.low == decision.decision_id.low);

    CHECK(burhan_adapter_request_cancel(handle, decision.decision_id) ==
          BURHAN_STATUS_OK);
    CHECK(burhan_adapter_request_cancel(handle, decision.decision_id) ==
          BURHAN_STATUS_INVALID_TRANSITION);
    feedback = make_feedback(decision.decision_id, BURHAN_FEEDBACK_INTERRUPTED);
    CHECK(burhan_adapter_feedback(handle, &feedback) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_feedback(handle, &feedback) ==
          BURHAN_STATUS_DUPLICATE_FEEDBACK);
    CHECK(burhan_adapter_request_cancel(handle, decision.decision_id) ==
          BURHAN_STATUS_INVALID_TRANSITION);

    feedback = make_feedback(replacement.decision_id, BURHAN_FEEDBACK_ACCEPTED);
    CHECK(burhan_adapter_feedback(handle, &feedback) == BURHAN_STATUS_OK);
    feedback = make_feedback(replacement.decision_id, BURHAN_FEEDBACK_COMPLETED);
    CHECK(burhan_adapter_feedback(handle, &feedback) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_feedback(handle, &feedback) ==
          BURHAN_STATUS_DUPLICATE_FEEDBACK);
    CHECK(burhan_adapter_request_cancel(handle, replacement.decision_id) ==
          BURHAN_STATUS_INVALID_TRANSITION);

    feedback = make_feedback((BurhanDecisionId){UINT64_MAX, UINT64_MAX},
                             BURHAN_FEEDBACK_FAILED);
    CHECK(burhan_adapter_feedback(handle, &feedback) ==
          BURHAN_STATUS_UNKNOWN_DECISION);

    CHECK(burhan_adapter_destroy(&handle) == BURHAN_STATUS_OK);
    CHECK(handle == NULL);
    CHECK(burhan_adapter_destroy(&handle) == BURHAN_STATUS_OK);
    return 0;
}

static int test_independent_handles_and_decision_ids(void) {
    BurhanAdapterConfig config_a = make_config();
    BurhanAdapterConfig config_b = make_config();
    config_b.seed = 99;
    BurhanAdapterHandle *a = NULL;
    BurhanAdapterHandle *b = NULL;
    BurhanAdapterHandle *control = NULL;
    CHECK(burhan_adapter_create(&config_a, &a) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_create(&config_b, &b) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_create(&config_b, &control) == BURHAN_STATUS_OK);

    BurhanCellInput cells_a[4];
    memset(cells_a, 0, sizeof(cells_a));
    cells_a[0].tile_type = BURHAN_TILE_EMPTY;
    cells_a[0].sign_source_id = -1;
    cells_a[1].x = 1;
    cells_a[1].tile_type = BURHAN_TILE_WALL;
    cells_a[1].sign_source_id = -1;
    cells_a[2].y = 1;
    cells_a[2].tile_type = BURHAN_TILE_EMPTY;
    cells_a[2].sign_source_id = -1;
    cells_a[3].x = 2;
    cells_a[3].tile_type = BURHAN_TILE_GOAL;
    cells_a[3].sign_source_id = -1;

    BurhanCellInput cells_b[3];
    memset(cells_b, 0, sizeof(cells_b));
    cells_b[0].tile_type = BURHAN_TILE_EMPTY;
    cells_b[0].sign_source_id = -1;
    cells_b[1].x = 1;
    cells_b[1].tile_type = BURHAN_TILE_EMPTY;
    cells_b[1].sign_source_id = -1;
    cells_b[2].x = 2;
    cells_b[2].tile_type = BURHAN_TILE_GOAL;
    cells_b[2].sign_source_id = -1;

    BurhanAdapterObservation obs_a = make_observation(1);
    obs_a.world.has_goal = 1;
    obs_a.world.goal_x = 2;
    obs_a.world.goal_y = 0;
    obs_a.world.visible_cells = cells_a;
    obs_a.world.visible_cell_count = 4;
    BurhanAdapterObservation obs_b = make_observation(1);
    obs_b.world.has_goal = 1;
    obs_b.world.goal_x = 2;
    obs_b.world.goal_y = 0;
    obs_b.world.visible_cells = cells_b;
    obs_b.world.visible_cell_count = 3;

    CHECK(burhan_adapter_observe(a, &obs_a) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_observe(b, &obs_b) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_observe(control, &obs_b) == BURHAN_STATUS_OK);

    uint64_t state_b_size = 0, control_state_size = 0;
    CHECK(burhan_adapter_save(b, NULL, 0, &state_b_size) ==
          BURHAN_STATUS_BUFFER_TOO_SMALL);
    CHECK(burhan_adapter_save(control, NULL, 0, &control_state_size) ==
          BURHAN_STATUS_BUFFER_TOO_SMALL);
    CHECK(state_b_size == control_state_size);
    uint8_t *state_b = (uint8_t *)malloc((size_t)state_b_size);
    uint8_t *control_state = (uint8_t *)malloc((size_t)control_state_size);
    if (state_b == NULL || control_state == NULL) {
        free(control_state);
        free(state_b);
        CHECK(0);
    }
    CHECK(burhan_adapter_save(b, state_b, state_b_size, &state_b_size) ==
          BURHAN_STATUS_OK);
    CHECK(burhan_adapter_save(control, control_state, control_state_size,
                                 &control_state_size) == BURHAN_STATUS_OK);
    CHECK(memcmp(state_b, control_state, (size_t)state_b_size) == 0);
    free(control_state);
    free(state_b);

    BurhanAdapterDecision decision_a = make_decision_output();
    BurhanAdapterDecision decision_b = make_decision_output();
    CHECK(burhan_adapter_decide(a, &decision_a) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_decide(b, &decision_b) == BURHAN_STATUS_OK);
    CHECK(decision_a.decision_id.high != decision_b.decision_id.high ||
          decision_a.decision_id.low != decision_b.decision_id.low);
    CHECK(decision_a.command.action != decision_b.command.action);

    BurhanAdapterFeedback cross_handle = make_feedback(
        decision_a.decision_id, BURHAN_FEEDBACK_COMPLETED);
    CHECK(burhan_adapter_feedback(b, &cross_handle) ==
          BURHAN_STATUS_UNKNOWN_DECISION);

    CHECK(burhan_adapter_destroy(&a) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_destroy(&b) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_destroy(&control) == BURHAN_STATUS_OK);
    return 0;
}

static int test_concurrent_decisions_and_out_of_order_feedback(void) {
    BurhanAdapterConfig config = make_config();
    BurhanAdapterHandle *handle = NULL;
    CHECK(burhan_adapter_create(&config, &handle) == BURHAN_STATUS_OK);

    BurhanAdapterObservation observation = make_observation(1);
    CHECK(burhan_adapter_observe(handle, &observation) == BURHAN_STATUS_OK);
    BurhanAdapterDecision first = make_decision_output();
    CHECK(burhan_adapter_decide(handle, &first) == BURHAN_STATUS_OK);

    observation = make_observation(2);
    observation.has_caused_by_decision = 1;
    observation.caused_by_decision = first.decision_id;
    CHECK(burhan_adapter_observe(handle, &observation) == BURHAN_STATUS_OK);
    BurhanAdapterDecision second = make_decision_output();
    CHECK(burhan_adapter_decide(handle, &second) == BURHAN_STATUS_OK);
    CHECK(second.has_superseded_decision == 1);
    CHECK(second.supersedes_decision_id.high == first.decision_id.high);
    CHECK(second.supersedes_decision_id.low == first.decision_id.low);

    observation = make_observation(3);
    observation.has_caused_by_decision = 1;
    observation.caused_by_decision = second.decision_id;
    CHECK(burhan_adapter_observe(handle, &observation) == BURHAN_STATUS_OK);
    BurhanAdapterDecision third = make_decision_output();
    CHECK(burhan_adapter_decide(handle, &third) == BURHAN_STATUS_OK);
    CHECK(third.has_superseded_decision == 1);
    CHECK(third.supersedes_decision_id.high == second.decision_id.high);
    CHECK(third.supersedes_decision_id.low == second.decision_id.low);

    CHECK(burhan_adapter_request_cancel(handle, first.decision_id) ==
          BURHAN_STATUS_OK);
    BurhanAdapterFeedback late_completion = make_feedback(
        first.decision_id, BURHAN_FEEDBACK_COMPLETED);
    CHECK(burhan_adapter_feedback(handle, &late_completion) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_feedback(handle, &late_completion) ==
          BURHAN_STATUS_DUPLICATE_FEEDBACK);
    CHECK(burhan_adapter_request_cancel(handle, first.decision_id) ==
          BURHAN_STATUS_INVALID_TRANSITION);

    BurhanAdapterFeedback out_of_order = make_feedback(
        second.decision_id, BURHAN_FEEDBACK_FAILED);
    CHECK(burhan_adapter_feedback(handle, &out_of_order) == BURHAN_STATUS_OK);
    out_of_order = make_feedback(third.decision_id, BURHAN_FEEDBACK_ACCEPTED);
    CHECK(burhan_adapter_feedback(handle, &out_of_order) == BURHAN_STATUS_OK);
    out_of_order = make_feedback(third.decision_id, BURHAN_FEEDBACK_INTERRUPTED);
    CHECK(burhan_adapter_feedback(handle, &out_of_order) == BURHAN_STATUS_OK);
    out_of_order = make_feedback(second.decision_id, BURHAN_FEEDBACK_FAILED);
    CHECK(burhan_adapter_feedback(handle, &out_of_order) ==
          BURHAN_STATUS_DUPLICATE_FEEDBACK);

    observation = make_observation(4);
    observation.has_caused_by_decision = 1;
    observation.caused_by_decision = third.decision_id;
    CHECK(burhan_adapter_observe(handle, &observation) == BURHAN_STATUS_OK);
    BurhanAdapterDecision rejected = make_decision_output();
    CHECK(burhan_adapter_decide(handle, &rejected) == BURHAN_STATUS_OK);
    BurhanAdapterFeedback invalid = make_feedback(rejected.decision_id, UINT32_MAX);
    CHECK(burhan_adapter_feedback(handle, &invalid) ==
          BURHAN_STATUS_INVALID_ARGUMENT);
    invalid = make_feedback(rejected.decision_id, BURHAN_FEEDBACK_REJECTED);
    CHECK(burhan_adapter_feedback(handle, &invalid) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_feedback(handle, &invalid) ==
          BURHAN_STATUS_DUPLICATE_FEEDBACK);

    BurhanAdapterFeedback unknown = make_feedback(
        (BurhanDecisionId){UINT64_MAX, UINT64_MAX},
        BURHAN_FEEDBACK_INTERRUPTED);
    CHECK(burhan_adapter_feedback(handle, &unknown) ==
          BURHAN_STATUS_UNKNOWN_DECISION);

    CHECK(burhan_adapter_destroy(&handle) == BURHAN_STATUS_OK);
    CHECK(handle == NULL);
    return 0;
}

static int test_save_load_round_trip(void) {
    BurhanAdapterConfig config = make_config();
    BurhanAdapterHandle *original = NULL;
    CHECK(burhan_adapter_create(&config, &original) == BURHAN_STATUS_OK);

    BurhanCellInput cells[3];
    memset(cells, 0, sizeof(cells));
    cells[0].tile_type = BURHAN_TILE_SIGN;
    cells[0].has_sign_claim = 1;
    cells[0].sign_kind = BURHAN_TILE_GOAL;
    cells[0].sign_x = 3;
    cells[0].sign_y = 0;
    cells[0].sign_source_id = 7;
    cells[1].x = 1;
    cells[1].tile_type = BURHAN_TILE_EMPTY;
    cells[1].sign_source_id = -1;
    cells[2].x = 2;
    cells[2].tile_type = BURHAN_TILE_GOAL;
    cells[2].sign_source_id = -1;

    BurhanAdapterObservation observation = make_observation(1);
    observation.world.energy = 72.0f;
    observation.world.has_goal = 1;
    observation.world.goal_x = 2;
    observation.world.visible_cells = cells;
    observation.world.visible_cell_count = 3;
    CHECK(burhan_adapter_observe(original, &observation) == BURHAN_STATUS_OK);

    BurhanAdapterDecision first = make_decision_output();
    CHECK(burhan_adapter_decide(original, &first) == BURHAN_STATUS_OK);
    BurhanAdapterFeedback accepted = make_feedback(
        first.decision_id, BURHAN_FEEDBACK_ACCEPTED);
    CHECK(burhan_adapter_feedback(original, &accepted) == BURHAN_STATUS_OK);

    uint64_t required = 0;
    CHECK(burhan_adapter_save(original, NULL, 0, &required) ==
          BURHAN_STATUS_BUFFER_TOO_SMALL);
    CHECK(required > 0);
    uint8_t *state = (uint8_t *)malloc((size_t)required);
    CHECK(state != NULL);
    CHECK(burhan_adapter_save(original, state, required - 1, &required) ==
          BURHAN_STATUS_BUFFER_TOO_SMALL);
    CHECK(burhan_adapter_save(original, state, required, &required) ==
          BURHAN_STATUS_OK);

    BurhanAdapterHandle *restored = NULL;
    state[required - 1] ^= 0x80;
    CHECK(burhan_adapter_load(state, required, &restored) ==
          BURHAN_STATUS_CORRUPT_STATE);
    CHECK(restored == NULL);
    state[required - 1] ^= 0x80;
    CHECK(burhan_adapter_load(state, required, &restored) == BURHAN_STATUS_OK);

    uint64_t restored_size = 0;
    CHECK(burhan_adapter_save(restored, NULL, 0, &restored_size) ==
          BURHAN_STATUS_BUFFER_TOO_SMALL);
    CHECK(restored_size == required);
    uint8_t *restored_state = (uint8_t *)malloc((size_t)restored_size);
    CHECK(restored_state != NULL);
    CHECK(burhan_adapter_save(restored, restored_state, restored_size, &restored_size) ==
          BURHAN_STATUS_OK);
    CHECK(memcmp(state, restored_state, (size_t)required) == 0);

    BurhanAdapterObservation next = make_observation(2);
    next.world.energy = 68.0f;
    next.world.last_action_event = BURHAN_EVENT_BLOCKED;
    next.has_caused_by_decision = 1;
    next.caused_by_decision = first.decision_id;
    CHECK(burhan_adapter_observe(original, &next) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_observe(restored, &next) == BURHAN_STATUS_OK);
    BurhanAdapterDecision next_original = make_decision_output();
    BurhanAdapterDecision next_restored = make_decision_output();
    CHECK(burhan_adapter_decide(original, &next_original) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_decide(restored, &next_restored) == BURHAN_STATUS_OK);
    CHECK(next_original.command.action == next_restored.command.action);
    CHECK(next_original.command.target_x == next_restored.command.target_x);
    CHECK(next_original.command.target_y == next_restored.command.target_y);
    CHECK(next_original.command.confidence == next_restored.command.confidence);
    CHECK(next_original.command.stress == next_restored.command.stress);
    CHECK(next_original.command.uncertainty == next_restored.command.uncertainty);

    free(restored_state);
    free(state);
    CHECK(burhan_adapter_destroy(&original) == BURHAN_STATUS_OK);
    CHECK(burhan_adapter_destroy(&restored) == BURHAN_STATUS_OK);
    return 0;
}

typedef struct ThreadArgs {
    uint64_t seed;
    int failed;
} ThreadArgs;

static void *run_independent_handle(void *raw_args) {
    ThreadArgs *args = (ThreadArgs *)raw_args;
    BurhanAdapterConfig config = make_config();
    config.seed = args->seed;
    BurhanAdapterHandle *handle = NULL;
    if (burhan_adapter_create(&config, &handle) != BURHAN_STATUS_OK) {
        args->failed = 1;
        return NULL;
    }

    BurhanDecisionId previous = {0, 0};
    for (uint64_t sequence = 1; sequence <= 64; ++sequence) {
        BurhanAdapterObservation observation = make_observation(sequence);
        if (sequence > 1) {
            observation.has_caused_by_decision = 1;
            observation.caused_by_decision = previous;
        }
        if (burhan_adapter_observe(handle, &observation) != BURHAN_STATUS_OK) {
            args->failed = 1;
            break;
        }
        BurhanAdapterDecision decision = make_decision_output();
        if (burhan_adapter_decide(handle, &decision) != BURHAN_STATUS_OK) {
            args->failed = 1;
            break;
        }
        previous = decision.decision_id;
        BurhanAdapterFeedback feedback = make_feedback(
            decision.decision_id, BURHAN_FEEDBACK_COMPLETED);
        if (burhan_adapter_feedback(handle, &feedback) != BURHAN_STATUS_OK) {
            args->failed = 1;
            break;
        }
    }
    if (burhan_adapter_destroy(&handle) != BURHAN_STATUS_OK || handle != NULL) {
        args->failed = 1;
    }
    return NULL;
}

static int test_concurrent_handles_and_repeated_lifecycle(void) {
    enum { THREAD_COUNT = 4, LIFECYCLE_COUNT = 256 };
    burhan_test_thread threads[THREAD_COUNT];
    BurhanTestThreadStart starts[THREAD_COUNT];
    ThreadArgs args[THREAD_COUNT];
    for (int i = 0; i < THREAD_COUNT; ++i) {
        args[i].seed = (uint64_t)(100 + i);
        args[i].failed = 0;
        starts[i].fn = run_independent_handle;
        starts[i].arg = &args[i];
        CHECK(burhan_test_thread_create(&threads[i], &starts[i]) == 0);
    }
    for (int i = 0; i < THREAD_COUNT; ++i) {
        CHECK(burhan_test_thread_join(threads[i]) == 0);
        CHECK(args[i].failed == 0);
    }

    BurhanAdapterConfig config = make_config();
    for (int i = 0; i < LIFECYCLE_COUNT; ++i) {
        BurhanAdapterHandle *handle = NULL;
        CHECK(burhan_adapter_create(&config, &handle) == BURHAN_STATUS_OK);
        CHECK(burhan_adapter_destroy(&handle) == BURHAN_STATUS_OK);
        CHECK(handle == NULL);
    }
    return 0;
}

static int test_legacy_c_api_compatibility(void) {
    BurhanBudgetConfig budget = burhan_default_config();
    BurhanBrainHandle *brain = burhan_brain_create(5, 100.0f, &budget);
    CHECK(brain != NULL);

    BurhanObservationInput observation;
    memset(&observation, 0, sizeof(observation));
    observation.step = 1;
    observation.energy = 100.0f;
    observation.max_energy = 100.0f;
    BurhanCommandOutput command;
    memset(&command, 0, sizeof(command));
    burhan_brain_step(brain, &observation, &command);
    CHECK(command.action <= BURHAN_ACTION_INTERACT);
    burhan_brain_destroy(brain);
    return 0;
}

int main(void) {
    CHECK(burhan_adapter_get_abi_version() ==
          ((BURHAN_ADAPTER_ABI_MAJOR << 16) | BURHAN_ADAPTER_ABI_MINOR));
    CHECK(test_lifecycle_and_feedback() == 0);
    CHECK(test_independent_handles_and_decision_ids() == 0);
    CHECK(test_concurrent_decisions_and_out_of_order_feedback() == 0);
    CHECK(test_save_load_round_trip() == 0);
    CHECK(test_concurrent_handles_and_repeated_lifecycle() == 0);
    CHECK(test_legacy_c_api_compatibility() == 0);
    puts("Universal adapter C consumer checks passed.");
    return 0;
}
