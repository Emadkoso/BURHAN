#ifndef BURHAN_C_API_H
#define BURHAN_C_API_H

#include <stdint.h>

#ifdef _WIN32
  #ifdef BURHAN_EXPORTS
    #define BURHAN_API __declspec(dllexport)
  #else
    #define BURHAN_API __declspec(dllimport)
  #endif
#else
  #define BURHAN_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* Tile types matching burhan.types.TileType */
typedef enum BurhanTileType {
    BURHAN_TILE_EMPTY   = 0,
    BURHAN_TILE_WALL    = 1,
    BURHAN_TILE_HAZARD  = 2,
    BURHAN_TILE_GOAL    = 3,
    BURHAN_TILE_KEY     = 4,
    BURHAN_TILE_DOOR    = 5,
    BURHAN_TILE_CACHE   = 6,
    BURHAN_TILE_SIGN    = 7,
    BURHAN_TILE_PIT     = 8,
    BURHAN_TILE_RELAY   = 9,
    BURHAN_TILE_GATE    = 10,
    BURHAN_TILE_UNKNOWN = 11
} BurhanTileType;

/* Overlay types matching burhan.types.OverlayType */
typedef enum BurhanOverlayType {
    BURHAN_OVERLAY_NONE  = 0,
    BURHAN_OVERLAY_CRACK = 1,
    BURHAN_OVERLAY_FIRE  = 2,
    BURHAN_OVERLAY_TRAP  = 3
} BurhanOverlayType;

/* Action types matching burhan.types.ActionType */
typedef enum BurhanActionType {
    BURHAN_ACTION_MOVE_N   = 0,
    BURHAN_ACTION_MOVE_S   = 1,
    BURHAN_ACTION_MOVE_E   = 2,
    BURHAN_ACTION_MOVE_W   = 3,
    BURHAN_ACTION_WAIT     = 4,
    BURHAN_ACTION_INTERACT = 5
} BurhanActionType;

/* Event codes matching WorldObservation.last_action_event */
typedef enum BurhanEventType {
    BURHAN_EVENT_NONE            = 0,
    BURHAN_EVENT_MOVED           = 1,
    BURHAN_EVENT_BLOCKED         = 2,
    BURHAN_EVENT_HAZARD          = 3,
    BURHAN_EVENT_CRACK           = 4,
    BURHAN_EVENT_TRAP            = 5,
    BURHAN_EVENT_PICKED_KEY      = 6,
    BURHAN_EVENT_UNLOCKED_DOOR   = 7,
    BURHAN_EVENT_COLLECTED_CACHE = 8,
    BURHAN_EVENT_GOAL_REACHED    = 9
} BurhanEventType;

/* Algorithm codes */
typedef enum BurhanAlgorithmType {
    BURHAN_ALGO_ASTAR        = 0,
    BURHAN_ALGO_ASTAR_CACHED = 1,
    BURHAN_ALGO_BFS          = 2,
    BURHAN_ALGO_WAIT         = 3,
    BURHAN_ALGO_INTERACT     = 4,
    BURHAN_ALGO_ESCAPE       = 5
} BurhanAlgorithmType;

/* Blittable POD cell perception (32 bytes, cache-aligned) */
typedef struct BurhanCellInput {
    int32_t x;
    int32_t y;
    uint8_t tile_type;       /* BurhanTileType */
    uint8_t overlay;         /* BurhanOverlayType */
    uint8_t has_sign_claim;  /* 0 or 1 */
    uint8_t sign_kind;       /* BurhanTileType */
    int32_t sign_x;
    int32_t sign_y;
    int32_t sign_source_id;  /* -1 if none */
    float   hazard_damage;   /* <= 0 if unknown/none */
    uint8_t relay_active;    /* 0 or 1 */
    uint8_t gate_open;       /* 0 or 1 */
    uint8_t reserved[2];
} BurhanCellInput;

/* Blittable POD observation input */
typedef struct BurhanObservationInput {
    int32_t step;
    int32_t pos_x;
    int32_t pos_y;
    float   energy;
    float   max_energy;
    int32_t goal_x;
    int32_t goal_y;
    uint8_t has_goal;
    uint8_t has_key;
    uint8_t goal_reached;
    uint8_t last_action_event; /* BurhanEventType */
    float   last_damage;
    int32_t visible_cell_count;
    const BurhanCellInput* visible_cells;
} BurhanObservationInput;

/* Blittable POD command output */
typedef struct BurhanCommandOutput {
    uint8_t action;           /* BurhanActionType */
    uint8_t algorithm_used;   /* BurhanAlgorithmType */
    uint8_t is_escaping_stuck;
    uint8_t info_loss;
    int32_t target_x;
    int32_t target_y;
    uint8_t has_target;
    uint8_t cached_fast_hit;  /* 1 if stepped via fast path */
    uint8_t reserved[2];
    float   confidence;
    float   stress;
    float   uncertainty;
    int32_t nodes_expanded;
    double  tick_time_ms;
} BurhanCommandOutput;

/* Configuration */
typedef struct BurhanBudgetConfig {
    int32_t max_nodes_expanded_per_tick; /* default 200 */
    int32_t max_belief_updates_per_tick; /* default 50 */
    int32_t max_belief_size;             /* default 10000 */
    int32_t re_plan_interval;            /* default 5 */
    int32_t local_uncertainty_radius;    /* default 5 */
    uint8_t lite_mode;                   /* 1 = skip prediction/meta/source trust for background NPCs */
    uint8_t reserved[3]; /* [0]=disable temporal memory, [1]=disable source calibration, [2]=disable trust-based route-risk ranking */
} BurhanBudgetConfig;

/* Diagnostic / Debug snapshot */
typedef struct BurhanBrainStats {
    int32_t total_ticks;
    int32_t belief_cell_count;
    int32_t false_trust_count;
    float   energy;
    float   stress;
    float   confidence;
    float   uncertainty;
    float   memory_pressure;
    int32_t total_nodes_expanded;
    int32_t replans_per_episode;
    uint64_t estimated_memory_bytes;
} BurhanBrainStats;

typedef struct BurhanBrainHandle BurhanBrainHandle;
typedef struct BurhanAdapterHandle BurhanAdapterHandle;

/*
 * Additive Universal NPC Adapter ABI. Existing burhan_brain_* declarations
 * remain unchanged. Input pointers are borrowed for the duration of a call;
 * output storage and save buffers are owned by the caller.
 */
#define BURHAN_ADAPTER_ABI_MAJOR 1u
#define BURHAN_ADAPTER_ABI_MINOR 0u

typedef enum BurhanStatus {
    BURHAN_STATUS_OK = 0,
    BURHAN_STATUS_INVALID_ARGUMENT = 1,
    BURHAN_STATUS_ABI_MISMATCH = 2,
    BURHAN_STATUS_STRUCT_TOO_SMALL = 3,
    BURHAN_STATUS_INVALID_STATE = 4,
    BURHAN_STATUS_STALE_OBSERVATION = 5,
    BURHAN_STATUS_UNKNOWN_DECISION = 6,
    BURHAN_STATUS_DUPLICATE_FEEDBACK = 7,
    BURHAN_STATUS_INVALID_TRANSITION = 8,
    BURHAN_STATUS_BUFFER_TOO_SMALL = 9,
    BURHAN_STATUS_UNSUPPORTED_STATE_VERSION = 10,
    BURHAN_STATUS_CORRUPT_STATE = 11,
    BURHAN_STATUS_ALLOCATION_FAILURE = 12
} BurhanStatus;

typedef struct BurhanDecisionId {
    uint64_t high;
    uint64_t low;
} BurhanDecisionId;

typedef struct BurhanAdapterConfig {
    uint32_t struct_size;
    uint32_t abi_major;
    uint64_t seed;
    float max_energy;
    BurhanBudgetConfig budget;
    uint8_t reserved[4];
} BurhanAdapterConfig;

typedef struct BurhanAdapterObservation {
    uint32_t struct_size;
    uint32_t abi_major;
    uint64_t observation_sequence;
    BurhanDecisionId caused_by_decision;
    uint8_t has_caused_by_decision;
    uint8_t reserved[7];
    BurhanObservationInput world;
} BurhanAdapterObservation;

typedef struct BurhanAdapterDecision {
    uint32_t struct_size;
    uint32_t abi_major;
    BurhanDecisionId decision_id;
    BurhanDecisionId supersedes_decision_id;
    uint64_t observation_sequence;
    uint8_t has_superseded_decision;
    uint8_t reserved[7];
    BurhanCommandOutput command;
} BurhanAdapterDecision;

typedef enum BurhanFeedbackStatus {
    BURHAN_FEEDBACK_ACCEPTED = 0,
    BURHAN_FEEDBACK_REJECTED = 1,
    BURHAN_FEEDBACK_COMPLETED = 2,
    BURHAN_FEEDBACK_INTERRUPTED = 3,
    BURHAN_FEEDBACK_FAILED = 4
} BurhanFeedbackStatus;

typedef struct BurhanAdapterFeedback {
    uint32_t struct_size;
    uint32_t abi_major;
    BurhanDecisionId decision_id;
    uint32_t status;
    uint32_t reserved;
} BurhanAdapterFeedback;

/* Lifecycle */
BURHAN_API BurhanBudgetConfig burhan_default_config(void);
BURHAN_API BurhanBrainHandle* burhan_brain_create(uint64_t seed, float max_energy, const BurhanBudgetConfig* config);
BURHAN_API void burhan_brain_destroy(BurhanBrainHandle* brain);
BURHAN_API void burhan_brain_reset_episode(BurhanBrainHandle* brain, float max_energy, uint8_t preserve_sources);

/* Single-NPC Step */
BURHAN_API void burhan_brain_step(
    BurhanBrainHandle* brain,
    const BurhanObservationInput* obs,
    BurhanCommandOutput* out_cmd
);

/* Fast cached step (skips full replan when cached path is valid) */
BURHAN_API void burhan_brain_step_cached_fast(
    BurhanBrainHandle* brain,
    const BurhanObservationInput* obs,
    BurhanCommandOutput* out_cmd
);

/* Batch stepping for N NPCs on a single thread */
BURHAN_API void burhan_brain_step_batch(
    BurhanBrainHandle** brains,
    const BurhanObservationInput* observations,
    BurhanCommandOutput* out_commands,
    int32_t count,
    uint8_t use_cached_fast
);

/* Frame-sliced / time-sliced batch stepping: processes as many NPCs as fit in max_budget_us,
   starting from *in_out_cursor and advancing *in_out_cursor modulo count.
   Returns the number of NPCs stepped in this frame. */
BURHAN_API int32_t burhan_brain_step_batch_sliced(
    BurhanBrainHandle** brains,
    const BurhanObservationInput* observations,
    BurhanCommandOutput* out_commands,
    int32_t count,
    int32_t* in_out_cursor,
    double max_budget_us,
    uint8_t use_cached_fast
);

/* Debug inspection */
BURHAN_API void burhan_brain_get_stats(const BurhanBrainHandle* brain, BurhanBrainStats* out_stats);
BURHAN_API float burhan_brain_get_source_trust(const BurhanBrainHandle* brain, int32_t source_id);

/* Universal NPC Adapter lifecycle. A handle belongs to exactly one NPC. */
BURHAN_API uint32_t burhan_adapter_get_abi_version(void);
BURHAN_API BurhanStatus burhan_adapter_create(
    const BurhanAdapterConfig* config,
    BurhanAdapterHandle** out_adapter
);
BURHAN_API BurhanStatus burhan_adapter_observe(
    BurhanAdapterHandle* adapter,
    const BurhanAdapterObservation* observation
);
BURHAN_API BurhanStatus burhan_adapter_decide(
    BurhanAdapterHandle* adapter,
    BurhanAdapterDecision* out_decision
);
BURHAN_API BurhanStatus burhan_adapter_request_cancel(
    BurhanAdapterHandle* adapter,
    BurhanDecisionId decision_id
);
BURHAN_API BurhanStatus burhan_adapter_feedback(
    BurhanAdapterHandle* adapter,
    const BurhanAdapterFeedback* feedback
);
BURHAN_API BurhanStatus burhan_adapter_save(
    const BurhanAdapterHandle* adapter,
    uint8_t* buffer,
    uint64_t buffer_capacity,
    uint64_t* out_required_size
);
BURHAN_API BurhanStatus burhan_adapter_load(
    const uint8_t* buffer,
    uint64_t buffer_size,
    BurhanAdapterHandle** out_adapter
);
BURHAN_API BurhanStatus burhan_adapter_destroy(
    BurhanAdapterHandle** adapter
);

#ifdef __cplusplus
}
#endif

#endif /* BURHAN_C_API_H */
