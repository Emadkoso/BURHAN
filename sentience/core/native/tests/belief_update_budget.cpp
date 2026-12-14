#include "../src/sentience_core.hpp"

#include <cstdint>
#include <iostream>
#include <vector>

int main() {
    constexpr int32_t kVisibleCells = 121;
    const SentienceBudgetConfig budget = sentience_default_config();
    if (budget.max_belief_updates_per_tick != 50) {
        std::cerr << "FAIL: expected default belief update budget 50, got "
                  << budget.max_belief_updates_per_tick << "\n";
        return 1;
    }

    sentience::BeliefStore beliefs(budget);
    std::vector<SentienceCellInput> cells(static_cast<size_t>(kVisibleCells));
    for (int32_t i = 0; i < kVisibleCells; ++i) {
        SentienceCellInput& cell = cells[static_cast<size_t>(i)];
        cell.x = i;
        cell.y = 0;
        cell.tile_type = SENTIENCE_TILE_EMPTY;
        cell.overlay = SENTIENCE_OVERLAY_NONE;
        cell.sign_source_id = -1;
        cell.gate_open = 1;
    }

    int32_t contradictions = 0;
    int32_t source_contradictions = 0;
    beliefs.update_from_observation(1, cells.data(), kVisibleCells,
                                    &contradictions, &source_contradictions);
    if (beliefs.cells.size() != 50) {
        std::cerr << "FAIL: first tick should process 50/121 cells, got "
                  << beliefs.cells.size() << "\n";
        return 1;
    }
    for (int32_t i = 0; i < 50; ++i) {
        if (!beliefs.get(i, 0)) {
            std::cerr << "FAIL: expected cell " << i << " after first tick\n";
            return 1;
        }
    }
    for (int32_t i = 50; i < kVisibleCells; ++i) {
        if (beliefs.get(i, 0)) {
            std::cerr << "FAIL: cell " << i << " unexpectedly processed on first tick\n";
            return 1;
        }
    }

    // Repeating the same full observation does not advance a hidden remainder queue.
    beliefs.update_from_observation(2, cells.data(), kVisibleCells,
                                    &contradictions, &source_contradictions);
    if (beliefs.cells.size() != 50) {
        std::cerr << "FAIL: repeated full observation unexpectedly processed a remainder; size="
                  << beliefs.cells.size() << "\n";
        return 1;
    }

    // Each call has its own 50-cell cap. The caller must retain and chunk the suffix.
    beliefs.update_from_observation(3, cells.data() + 50, 50,
                                    &contradictions, &source_contradictions);
    if (beliefs.cells.size() != 100) {
        std::cerr << "FAIL: second explicit 50-cell chunk should bring the total to 100; got "
                  << beliefs.cells.size() << "\n";
        return 1;
    }

    beliefs.update_from_observation(4, cells.data() + 100, 21,
                                    &contradictions, &source_contradictions);
    if (beliefs.cells.size() != static_cast<size_t>(kVisibleCells)) {
        std::cerr << "FAIL: final 21-cell chunk should complete the set; got "
                  << beliefs.cells.size() << "\n";
        return 1;
    }

    std::cout << "PASS: budget=50; repeated full input stays=50; "
                 "explicit chunks 50+50+21 complete 121/121\n";
    return 0;
}
