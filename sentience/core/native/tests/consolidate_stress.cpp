#include "../src/sentience_core.hpp"

#include <cstdint>
#include <iostream>
#include <vector>

int main() {
    constexpr int32_t kInputCells = 4096;
    constexpr int32_t kMemoryLimit = 128;
    constexpr int32_t kRounds = 4;

    SentienceBudgetConfig budget{};
    budget.max_nodes_expanded_per_tick = 200;
    budget.max_belief_updates_per_tick = kInputCells;
    budget.max_belief_size = kMemoryLimit;
    budget.re_plan_interval = 5;
    budget.local_uncertainty_radius = 5;
    budget.lite_mode = 1;

    sentience::BeliefStore beliefs(budget);
    std::vector<SentienceCellInput> visible(static_cast<size_t>(kInputCells));

    for (int32_t round = 1; round <= kRounds; ++round) {
        const int32_t goal_x = round * 10000 + (kInputCells - 1);
        const int32_t goal_y = (kInputCells - 1) % 17;

        for (int32_t i = 0; i < kInputCells; ++i) {
            SentienceCellInput cell{};
            cell.x = round * 10000 + i;
            cell.y = i % 17;
            cell.tile_type = (i == kInputCells - 1)
                ? SENTIENCE_TILE_GOAL
                : ((i % 29 == 0) ? SENTIENCE_TILE_WALL : SENTIENCE_TILE_EMPTY);
            cell.overlay = SENTIENCE_OVERLAY_NONE;
            cell.sign_source_id = -1;
            cell.gate_open = 1;
            visible[static_cast<size_t>(i)] = cell;
        }

        int32_t contradictions = 0;
        int32_t source_contradictions = 0;
        beliefs.update_from_observation(
            round, visible.data(), kInputCells,
            &contradictions, &source_contradictions);

        if (beliefs.cells.size() > static_cast<size_t>(kMemoryLimit)) {
            std::cerr << "FAIL: memory limit exceeded after round " << round
                      << ": " << beliefs.cells.size() << "\n";
            return 1;
        }

        if (beliefs.cells.size() != static_cast<size_t>(kMemoryLimit)) {
            std::cerr << "FAIL: expected consolidation to retain exactly "
                      << kMemoryLimit << " cells, got " << beliefs.cells.size()
                      << " after round " << round << "\n";
            return 2;
        }

        if (beliefs.get(goal_x, goal_y) == nullptr) {
            std::cerr << "FAIL: current goal cell was discarded in round "
                      << round << "\n";
            return 3;
        }

        std::cout << "round=" << round
                  << " input_cells=" << kInputCells
                  << " retained_cells=" << beliefs.cells.size()
                  << " goal_retained=1\n";
    }

    std::cout << "PASS: memory-pressure consolidation bounded the belief store "
              << "and retained the current goal in all " << kRounds
              << " rounds.\n";
    return 0;
}
