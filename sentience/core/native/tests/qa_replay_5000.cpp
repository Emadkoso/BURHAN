#include "sentience_c_api.h"

#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

namespace {

constexpr int kReplayTicks = 5000;
constexpr uint64_t kSeed = 0x53454E5449454E43ULL;

struct RecordedTick {
    SentienceObservationInput observation{};
    std::array<SentienceCellInput, 9> cells{};
    SentienceCommandOutput expected{};
};

uint32_t float_bits(float value) {
    uint32_t bits = 0;
    std::memcpy(&bits, &value, sizeof(bits));
    return bits;
}

void hash_u32(uint64_t& hash, uint32_t value) {
    for (int i = 0; i < 4; ++i) {
        hash ^= static_cast<uint8_t>(value >> (i * 8));
        hash *= 1099511628211ULL;
    }
}

void hash_u64(uint64_t& hash, uint64_t value) {
    for (int i = 0; i < 8; ++i) {
        hash ^= static_cast<uint8_t>(value >> (i * 8));
        hash *= 1099511628211ULL;
    }
}

bool same_decision(const SentienceCommandOutput& a,
                   const SentienceCommandOutput& b) {
    return a.action == b.action &&
           a.algorithm_used == b.algorithm_used &&
           a.is_escaping_stuck == b.is_escaping_stuck &&
           a.info_loss == b.info_loss &&
           a.target_x == b.target_x &&
           a.target_y == b.target_y &&
           a.has_target == b.has_target &&
           a.cached_fast_hit == b.cached_fast_hit &&
           a.confidence == b.confidence &&
           a.stress == b.stress &&
           a.uncertainty == b.uncertainty &&
           a.nodes_expanded == b.nodes_expanded;
}

void add_decision_to_hash(uint64_t& hash, int tick,
                          const SentienceCommandOutput& decision) {
    hash_u32(hash, static_cast<uint32_t>(tick));
    hash_u32(hash, decision.action);
    hash_u32(hash, decision.algorithm_used);
    hash_u32(hash, decision.is_escaping_stuck);
    hash_u32(hash, decision.info_loss);
    hash_u32(hash, static_cast<uint32_t>(decision.target_x));
    hash_u32(hash, static_cast<uint32_t>(decision.target_y));
    hash_u32(hash, decision.has_target);
    hash_u32(hash, decision.cached_fast_hit);
    hash_u32(hash, float_bits(decision.confidence));
    hash_u32(hash, float_bits(decision.stress));
    hash_u32(hash, float_bits(decision.uncertainty));
    hash_u32(hash, static_cast<uint32_t>(decision.nodes_expanded));
}

void record_observations(std::vector<RecordedTick>& recording) {
    for (int tick = 0; tick < kReplayTicks; ++tick) {
        RecordedTick& entry = recording[static_cast<size_t>(tick)];
        const int x = (tick * 7) % 37 - 18;
        const int y = (tick * 11) % 29 - 14;

        entry.observation.step = tick + 1;
        entry.observation.pos_x = x;
        entry.observation.pos_y = y;
        entry.observation.energy = 100.0f - static_cast<float>(tick % 101) * 0.25f;
        entry.observation.max_energy = 100.0f;
        entry.observation.goal_x = 18;
        entry.observation.goal_y = 18;
        entry.observation.has_goal = 1;
        entry.observation.has_key = static_cast<uint8_t>((tick / 17) % 2);
        entry.observation.goal_reached = 0;
        entry.observation.last_action_event =
            static_cast<uint8_t>((tick % 13 == 0) ? SENTIENCE_EVENT_BLOCKED :
                                 (tick % 19 == 0) ? SENTIENCE_EVENT_HAZARD :
                                 SENTIENCE_EVENT_MOVED);
        entry.observation.last_damage =
            entry.observation.last_action_event == SENTIENCE_EVENT_HAZARD ? 2.0f : 0.0f;
        entry.observation.visible_cell_count =
            static_cast<int32_t>(entry.cells.size());
        entry.observation.visible_cells = entry.cells.data();

        size_t index = 0;
        for (int dy = -1; dy <= 1; ++dy) {
            for (int dx = -1; dx <= 1; ++dx) {
                SentienceCellInput& cell = entry.cells[index++];
                cell = {};
                cell.x = x + dx;
                cell.y = y + dy;
                cell.sign_source_id = -1;
                if (dx == 0 && dy == 0) {
                    cell.tile_type = SENTIENCE_TILE_EMPTY;
                } else {
                    const int mixed = (cell.x * 31 + cell.y * 17 + tick / 23 * 7);
                    const int bucket = ((mixed % 17) + 17) % 17;
                    cell.tile_type = static_cast<uint8_t>(
                        bucket == 0 ? SENTIENCE_TILE_WALL :
                        bucket == 1 ? SENTIENCE_TILE_HAZARD :
                        bucket == 2 ? SENTIENCE_TILE_CACHE :
                        SENTIENCE_TILE_EMPTY);
                }
                cell.hazard_damage =
                    cell.tile_type == SENTIENCE_TILE_HAZARD ? 3.0f : 0.0f;
            }
        }
    }
}

}  // namespace

int main() {
    std::vector<RecordedTick> recording(static_cast<size_t>(kReplayTicks));
    record_observations(recording);

    const SentienceBudgetConfig budget = sentience_default_config();
    SentienceBrainHandle* recording_brain =
        sentience_brain_create(kSeed, 100.0f, &budget);
    if (recording_brain == nullptr) {
        std::fprintf(stderr, "Replay test: failed to create recording brain.\n");
        return 1;
    }

    const char* csv_path = std::getenv("SENTIENCE_REPLAY_CSV");
    if (csv_path == nullptr || csv_path[0] == '\0') {
        csv_path = "qa-replay-decisions.csv";
    }
    std::FILE* csv = std::fopen(csv_path, "w");
    if (csv == nullptr) {
        std::fprintf(stderr, "Replay test: cannot open CSV output '%s'.\n", csv_path);
        sentience_brain_destroy(recording_brain);
        return 1;
    }
    std::fprintf(csv, "tick,action,algorithm_used,is_escaping_stuck,info_loss,target_x,target_y,has_target,cached_fast_hit,confidence,confidence_bits,stress,stress_bits,uncertainty,uncertainty_bits,nodes_expanded\n");

    uint64_t fingerprint = 14695981039346656037ULL;
    for (int tick = 0; tick < kReplayTicks; ++tick) {
        RecordedTick& entry = recording[static_cast<size_t>(tick)];
        sentience_brain_step(recording_brain, &entry.observation, &entry.expected);
        add_decision_to_hash(fingerprint, tick, entry.expected);

        std::fprintf(
            csv,
            "%d,%u,%u,%u,%u,%d,%d,%u,%u,%.9g,%08x,%.9g,%08x,%.9g,%08x,%d\n",
            tick + 1,
            static_cast<unsigned>(entry.expected.action),
            static_cast<unsigned>(entry.expected.algorithm_used),
            static_cast<unsigned>(entry.expected.is_escaping_stuck),
            static_cast<unsigned>(entry.expected.info_loss),
            entry.expected.target_x,
            entry.expected.target_y,
            static_cast<unsigned>(entry.expected.has_target),
            static_cast<unsigned>(entry.expected.cached_fast_hit),
            static_cast<double>(entry.expected.confidence),
            static_cast<unsigned>(float_bits(entry.expected.confidence)),
            static_cast<double>(entry.expected.stress),
            static_cast<unsigned>(float_bits(entry.expected.stress)),
            static_cast<double>(entry.expected.uncertainty),
            static_cast<unsigned>(float_bits(entry.expected.uncertainty)),
            entry.expected.nodes_expanded);
    }
    const int csv_close_result = std::fclose(csv);
    if (csv_close_result != 0) {
        std::fprintf(stderr, "Replay test: failed to finalize CSV output '%s'.\n", csv_path);
        sentience_brain_destroy(recording_brain);
        return 1;
    }
    std::printf("QA_REPLAY_CSV=%s\n", csv_path);
    sentience_brain_destroy(recording_brain);

    SentienceBrainHandle* replay_brain =
        sentience_brain_create(kSeed, 100.0f, &budget);
    if (replay_brain == nullptr) {
        std::fprintf(stderr, "Replay test: failed to create fresh replay brain.\n");
        return 1;
    }

    uint64_t replay_fingerprint = 14695981039346656037ULL;
    for (int tick = 0; tick < kReplayTicks; ++tick) {
        const RecordedTick& entry = recording[static_cast<size_t>(tick)];
        SentienceCommandOutput replayed{};
        sentience_brain_step(replay_brain, &entry.observation, &replayed);
        if (!same_decision(entry.expected, replayed)) {
            std::fprintf(stderr,
                         "Replay mismatch at tick %d: expected action=%u target=(%d,%d), "
                         "actual action=%u target=(%d,%d).\n",
                         tick + 1, entry.expected.action, entry.expected.target_x,
                         entry.expected.target_y, replayed.action,
                         replayed.target_x, replayed.target_y);
            sentience_brain_destroy(replay_brain);
            return 2;
        }
        add_decision_to_hash(replay_fingerprint, tick, replayed);
    }
    sentience_brain_destroy(replay_brain);

    if (fingerprint != replay_fingerprint) {
        std::fprintf(stderr, "Replay fingerprint mismatch.\n");
        return 3;
    }

    std::printf("QA_REPLAY_TICKS=%d\n", kReplayTicks);
    std::printf("QA_REPLAY_FINGERPRINT=%016llx\n",
                static_cast<unsigned long long>(replay_fingerprint));
    std::puts("QA replay passed: all 5000 recorded observations reproduced every decision.");
    return 0;
}
