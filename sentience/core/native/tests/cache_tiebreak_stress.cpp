#include "../src/sentience_core.hpp"

#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

namespace {
struct Cache {
    int32_t x;
    int32_t y;
};

Cache choose_cache(const std::vector<Cache>& caches, int32_t px, int32_t py) {
    int32_t best_distance = INT32_MAX;
    uint64_t best_key = UINT64_MAX;
    Cache best{px, py};
    for (const Cache& cache : caches) {
        const int32_t distance = std::abs(cache.x - px) +
                                 std::abs(cache.y - py);
        const uint64_t key = sentience::pack_coord(cache.x, cache.y);
        if (sentience::prefer_cache_candidate(
                distance, key, best_distance, best_key)) {
            best_distance = distance;
            best_key = key;
            best = cache;
        }
    }
    return best;
}

bool same_bytes(const std::vector<uint8_t>& a,
                const std::vector<uint8_t>& b) {
    return a == b;
}
} // namespace

int main() {
    const std::vector<Cache> forward{{4, 0}, {-4, 0}, {0, 7}, {1, 1}};
    std::vector<Cache> reverse = forward;
    std::reverse(reverse.begin(), reverse.end());

    const Cache a = choose_cache(forward, 0, 0);
    const Cache b = choose_cache(reverse, 0, 0);
    if (a.x != b.x || a.y != b.y || a.x != -4 || a.y != 0) {
        std::cerr << "FAIL: reversed tied-cache insertion changed selection; "
                  << "forward=(" << a.x << "," << a.y << ") reverse=("
                  << b.x << "," << b.y << ")\n";
        return 1;
    }

    SentienceBudgetConfig budget{};
    budget.max_nodes_expanded_per_tick = 200;
    budget.max_belief_updates_per_tick = 64;
    budget.max_belief_size = 256;
    budget.re_plan_interval = 5;
    budget.local_uncertainty_radius = 5;
    budget.lite_mode = 1;

    std::vector<SentienceCellInput> cells;
    for (int32_t i = 0; i < 24; ++i) {
        SentienceCellInput cell{};
        cell.x = (i * 7) % 19 - 9;
        cell.y = (i * 11) % 23 - 11;
        cell.tile_type = (i % 3 == 0) ? SENTIENCE_TILE_CACHE
                                     : SENTIENCE_TILE_EMPTY;
        cell.overlay = SENTIENCE_OVERLAY_NONE;
        cell.sign_source_id = -1;
        cell.gate_open = 1;
        cells.push_back(cell);
    }
    std::vector<SentienceCellInput> reversed_cells = cells;
    std::reverse(reversed_cells.begin(), reversed_cells.end());

    SentienceObservationInput obs{};
    obs.step = 1;
    obs.pos_x = 0;
    obs.pos_y = 0;
    obs.energy = 80.0f;
    obs.max_energy = 100.0f;
    obs.has_goal = 1;
    obs.goal_x = 12;
    obs.goal_y = 12;
    obs.visible_cell_count = static_cast<int32_t>(cells.size());
    obs.visible_cells = cells.data();

    sentience::BrainInstance first(1234, 100.0f, budget);
    sentience::BrainInstance second(1234, 100.0f, budget);
    first.observe(obs);
    obs.visible_cells = reversed_cells.data();
    second.observe(obs);

    std::vector<uint8_t> state_a;
    std::vector<uint8_t> state_b;
    if (!first.serialize_state(state_a) || !second.serialize_state(state_b)) {
        std::cerr << "FAIL: state serialization failed\n";
        return 2;
    }
    if (!same_bytes(state_a, state_b)) {
        std::cerr << "FAIL: equivalent beliefs serialized differently after "
                     "reversed observation insertion\n";
        return 3;
    }

    std::cout << "PASS: cache tie-break is insertion-order independent; "
                 "equivalent belief states serialize to identical bytes.\n";
    return 0;
}
