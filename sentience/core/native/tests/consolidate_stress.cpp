#include "../src/sentience_core.hpp"

#include <algorithm>
#include <cstdint>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <vector>

namespace {

uint64_t hash_u32(uint64_t hash, uint32_t value) {
    for (unsigned shift = 0; shift < 32; shift += 8) {
        hash ^= static_cast<uint8_t>((value >> shift) & 0xffU);
        hash *= 1099511628211ULL;
    }
    return hash;
}

uint64_t hash_cell(uint64_t hash, const sentience::BeliefCell& cell) {
    uint32_t confidence_bits = 0;
    uint32_t damage_bits = 0;
    std::memcpy(&confidence_bits, &cell.confidence, sizeof(confidence_bits));
    std::memcpy(&damage_bits, &cell.observed_damage, sizeof(damage_bits));

    hash = hash_u32(hash, static_cast<uint32_t>(cell.x));
    hash = hash_u32(hash, static_cast<uint32_t>(cell.y));
    hash = hash_u32(hash, cell.tile_type);
    hash = hash_u32(hash, cell.overlay);
    hash = hash_u32(hash, cell.source_type);
    hash = hash_u32(hash, cell.gate_open);
    hash = hash_u32(hash, cell.relay_active);
    hash = hash_u32(hash, static_cast<uint32_t>(cell.sign_source_id));
    hash = hash_u32(hash, static_cast<uint32_t>(cell.first_seen_step));
    hash = hash_u32(hash, static_cast<uint32_t>(cell.last_seen_step));
    hash = hash_u32(hash, confidence_bits);
    hash = hash_u32(hash, damage_bits);
    return hash;
}

float retention_score(const sentience::BeliefCell& cell) {
    float score = cell.confidence * 10.0f +
                  static_cast<float>(cell.last_seen_step) * 0.01f;
    if (cell.tile_type == SENTIENCE_TILE_GOAL ||
        cell.tile_type == SENTIENCE_TILE_KEY ||
        cell.tile_type == SENTIENCE_TILE_DOOR) {
        score += 100.0f;
    }
    return score;
}

bool same_cell(const sentience::BeliefCell& a,
               const sentience::BeliefCell& b) {
    return a.x == b.x && a.y == b.y &&
           a.tile_type == b.tile_type && a.overlay == b.overlay &&
           a.source_type == b.source_type && a.gate_open == b.gate_open &&
           a.relay_active == b.relay_active &&
           a.sign_source_id == b.sign_source_id &&
           a.first_seen_step == b.first_seen_step &&
           a.last_seen_step == b.last_seen_step &&
           a.confidence == b.confidence &&
           a.observed_damage == b.observed_damage;
}

} // namespace

// Score ordering is intentionally unique (one final goal and monotonic steps),
// allowing exact retained-set verification across standard-library implementations.
int main() {
    constexpr int32_t kInputCellsPerRound = 4096;
    constexpr int32_t kMemoryLimit = 128;
    constexpr int32_t kRounds = 4;

    SentienceBudgetConfig budget{};
    budget.max_nodes_expanded_per_tick = 200;
    budget.max_belief_updates_per_tick = 1;
    budget.max_belief_size = kMemoryLimit;
    budget.re_plan_interval = 5;
    budget.local_uncertainty_radius = 5;
    budget.lite_mode = 1;

    sentience::BeliefStore beliefs(budget);
    std::vector<sentience::BeliefCell> observed;
    observed.reserve(static_cast<size_t>(kInputCellsPerRound * kRounds));

    for (int32_t round = 1; round <= kRounds; ++round) {
        const int32_t goal_x =
            round * 10000 + (kInputCellsPerRound - 1);
        const int32_t goal_y = (kInputCellsPerRound - 1) % 17;

        for (int32_t i = 0; i < kInputCellsPerRound; ++i) {
            const int32_t step =
                (round - 1) * kInputCellsPerRound + i + 1;
            SentienceCellInput input{};
            input.x = round * 10000 + i;
            input.y = i % 17;
            input.tile_type =
                (round == kRounds && i == kInputCellsPerRound - 1)
                    ? SENTIENCE_TILE_GOAL
                    : ((i % 29 == 0) ? SENTIENCE_TILE_WALL
                                     : SENTIENCE_TILE_EMPTY);
            input.overlay = SENTIENCE_OVERLAY_NONE;
            input.sign_source_id = -1;
            input.gate_open = 1;

            int32_t contradictions = 0;
            int32_t source_contradictions = 0;
            beliefs.update_from_observation(
                step, &input, 1, &contradictions, &source_contradictions);

            sentience::BeliefCell expected{};
            expected.x = input.x;
            expected.y = input.y;
            expected.tile_type = input.tile_type;
            expected.overlay = input.overlay;
            expected.source_type = 0;
            expected.gate_open = input.gate_open;
            expected.relay_active = input.relay_active;
            expected.sign_source_id = input.sign_source_id;
            expected.first_seen_step = step;
            expected.last_seen_step = step;
            expected.confidence = 1.0f;
            expected.observed_damage = 0.0f;
            observed.push_back(expected);

            if (beliefs.cells.size() > static_cast<size_t>(kMemoryLimit)) {
                std::cerr << "FAIL: memory limit exceeded at step "
                          << step << ": " << beliefs.cells.size() << "\n";
                return 1;
            }
        }

        if (beliefs.cells.size() == 0 ||
            beliefs.cells.size() > static_cast<size_t>(kMemoryLimit)) {
            std::cerr << "FAIL: invalid retained-cell count after round "
                      << round << ": " << beliefs.cells.size() << "\n";
            return 2;
        }

        std::vector<sentience::BeliefCell> expected_retained = observed;
        std::sort(expected_retained.begin(), expected_retained.end(),
                  [](const auto& a, const auto& b) {
                      const float sa = retention_score(a);
                      const float sb = retention_score(b);
                      if (sa != sb) return sa > sb;
                      if (a.x != b.x) return a.x < b.x;
                      return a.y < b.y;
                  });
        expected_retained.resize(beliefs.cells.size());
        std::sort(expected_retained.begin(), expected_retained.end(),
                  [](const auto& a, const auto& b) {
                      if (a.x != b.x) return a.x < b.x;
                      return a.y < b.y;
                  });

        std::vector<sentience::BeliefCell> actual_retained;
        actual_retained.reserve(beliefs.cells.size());
        beliefs.cells.for_each([&](uint64_t, const sentience::BeliefCell& cell) {
            actual_retained.push_back(cell);
        });
        std::sort(actual_retained.begin(), actual_retained.end(),
                  [](const auto& a, const auto& b) {
                      if (a.x != b.x) return a.x < b.x;
                      return a.y < b.y;
                  });

        if (actual_retained.size() != expected_retained.size()) {
            std::cerr << "FAIL: retained count differs from reference set\n";
            return 3;
        }

        uint64_t fingerprint = 14695981039346656037ULL;
        for (size_t i = 0; i < actual_retained.size(); ++i) {
            if (!same_cell(actual_retained[i], expected_retained[i])) {
                std::cerr << "FAIL: retained cell content/selection mismatch"
                          << " after round " << round
                          << " at sorted index " << i
                          << " actual=(" << actual_retained[i].x << ","
                          << actual_retained[i].y << ") expected=("
                          << expected_retained[i].x << ","
                          << expected_retained[i].y << ")\n";
                return 4;
            }
            fingerprint = hash_cell(fingerprint, actual_retained[i]);
        }

        if (round == kRounds && beliefs.get(goal_x, goal_y) == nullptr) {
            std::cerr << "FAIL: final goal cell was discarded\n";
            return 5;
        }

        std::cout << "round=" << round
                  << " input_cells=" << observed.size()
                  << " retained_cells=" << actual_retained.size()
                  << " goal_retained="
                  << ((round == kRounds &&
                       beliefs.get(goal_x, goal_y) != nullptr) ? 1 : 0)
                  << " fingerprint=" << std::hex << std::setw(16)
                  << std::setfill('0') << fingerprint << std::dec << "\n";
    }

    std::cout << "PASS: consolidation retained the reference top-ranked cells "
              << "with exact field equality and deterministic fingerprints.\n";
    return 0;
}
