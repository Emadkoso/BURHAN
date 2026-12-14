#include "../src/sentience_core.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <limits>
#include <vector>

namespace {
struct Cache { int32_t x; int32_t y; };

Cache choose_cache(const std::vector<Cache>& caches, int32_t px, int32_t py) {
    int32_t best_distance = std::numeric_limits<int32_t>::max();
    uint64_t best_key = std::numeric_limits<uint64_t>::max();
    Cache best{px, py};
    for (const Cache& cache : caches) {
        const int32_t distance = std::abs(cache.x - px) + std::abs(cache.y - py);
        const uint64_t key = sentience::pack_coord(cache.x, cache.y);
        if (sentience::prefer_cache_candidate(distance, key, best_distance, best_key)) {
            best_distance = distance;
            best_key = key;
            best = cache;
        }
    }
    return best;
}

bool same_cache(Cache a, Cache b) { return a.x == b.x && a.y == b.y; }

SentienceBudgetConfig test_budget() {
    SentienceBudgetConfig budget{};
    budget.max_nodes_expanded_per_tick = 200;
    budget.max_belief_updates_per_tick = 64;
    budget.max_belief_size = 256;
    budget.re_plan_interval = 5;
    budget.local_uncertainty_radius = 5;
    budget.lite_mode = 1;
    return budget;
}

bool build_state(const std::vector<SentienceCellInput>& cells,
                 std::vector<uint8_t>& state) {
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
    sentience::BrainInstance brain(1234, 100.0f, test_budget());
    brain.observe(obs);
    return brain.serialize_state(state);
}
} // namespace

int main() {
    // Three-way equal-distance tie: all six insertion permutations must agree.
    std::vector<Cache> three{{1, 0}, {-1, 0}, {0, 1}};
    std::sort(three.begin(), three.end(), [](Cache a, Cache b) {
        return sentience::pack_coord(a.x, a.y) < sentience::pack_coord(b.x, b.y);
    });
    const Cache expected_three = choose_cache(three, 0, 0);
    int permutations = 0;
    do {
        if (!same_cache(choose_cache(three, 0, 0), expected_three)) {
            std::cerr << "FAIL: three-way tie depends on insertion order\n";
            return 1;
        }
        ++permutations;
    } while (std::next_permutation(three.begin(), three.end(),
        [](Cache a, Cache b) {
            return sentience::pack_coord(a.x, a.y) < sentience::pack_coord(b.x, b.y);
        }));
    if (permutations != 6) return 2;

    // Mixed tie: two nearest caches tie; a third cache is farther away.
    const std::vector<Cache> mixed_a{{1, 0}, {-1, 0}, {0, 6}};
    const std::vector<Cache> mixed_b{{0, 6}, {-1, 0}, {1, 0}};
    const Cache mixed_expected = choose_cache(mixed_a, 0, 0);
    if (!same_cache(mixed_expected, choose_cache(mixed_b, 0, 0)) ||
        mixed_expected.x != 1 || mixed_expected.y != 0) {
        std::cerr << "FAIL: mixed-distance tie selected an unstable winner\n";
        return 3;
    }

    // More than four entries: several equal nearest candidates and distant entries.
    const std::vector<Cache> many_a{
        {8, 0}, {1, 0}, {-1, 0}, {0, 1}, {0, -1}, {5, 5}, {-7, 2}
    };
    std::vector<Cache> many_b = many_a;
    std::reverse(many_b.begin(), many_b.end());
    if (!same_cache(choose_cache(many_a, 0, 0), choose_cache(many_b, 0, 0))) {
        std::cerr << "FAIL: >4 cache candidates depend on insertion order\n";
        return 4;
    }

    // Same-platform regression: upsert the same 24-cell set in orders A and B.
    std::vector<SentienceCellInput> cells;
    for (int32_t i = 0; i < 24; ++i) {
        SentienceCellInput cell{};
        cell.x = (i * 7) % 19 - 9;
        cell.y = (i * 11) % 23 - 11;
        cell.tile_type = (i % 3 == 0) ? SENTIENCE_TILE_CACHE : SENTIENCE_TILE_EMPTY;
        cell.overlay = SENTIENCE_OVERLAY_NONE;
        cell.sign_source_id = -1;
        cell.gate_open = 1;
        cells.push_back(cell);
    }
    if (cells.size() != 24) {
        std::cerr << "FAIL: same-platform fixture must contain exactly 24 cells\n";
        return 10;
    }
    std::vector<SentienceCellInput> reversed_cells = cells;
    std::reverse(reversed_cells.begin(), reversed_cells.end());
    std::vector<uint8_t> state_a, state_b;
    if (!build_state(cells, state_a) || !build_state(reversed_cells, state_b) ||
        state_a != state_b) {
        std::cerr << "FAIL: same-platform different-insertion-order changed canonical serialized bytes\n";
        return 5;
    }

    // Round-trip v2, then emulate a legacy v1 header. Both must load and re-save as v2.
    sentience::BrainInstance restored(1, 100.0f, test_budget());
    if (!restored.deserialize_state(state_a.data(), state_a.size())) {
        std::cerr << "FAIL: v2 state failed to deserialize\n";
        return 6;
    }
    std::vector<uint8_t> roundtrip;
    if (!restored.serialize_state(roundtrip) || roundtrip != state_a) {
        std::cerr << "FAIL: v2 serialize/deserialize round-trip changed bytes\n";
        return 7;
    }

    std::vector<uint8_t> legacy_v1 = state_a;
    legacy_v1[0] = 1; legacy_v1[1] = 0; legacy_v1[2] = 0; legacy_v1[3] = 0;
    sentience::BrainInstance legacy_restored(1, 100.0f, test_budget());
    if (!legacy_restored.deserialize_state(legacy_v1.data(), legacy_v1.size())) {
        std::cerr << "FAIL: legacy v1 state was not accepted\n";
        return 8;
    }
    std::vector<uint8_t> migrated;
    if (!legacy_restored.serialize_state(migrated) || migrated != state_a ||
        migrated[0] != static_cast<uint8_t>(sentience::SENTIENCE_STATE_VERSION)) {
        std::cerr << "FAIL: legacy v1 state did not migrate to canonical v2\n";
        return 9;
    }

    std::cout << "PASS: 3-way (6 permutations), mixed, >4 cache ties; "
                 "canonical serialization; v1->v2 migration; round-trip.\n";
    return 0;
}
