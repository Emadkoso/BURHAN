#include "../include/sentience_c_api.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <vector>

namespace {
constexpr int32_t kWorldSize = 64;
constexpr int32_t kVisibleRadius = 5;
constexpr int32_t kVisibleWidth = kVisibleRadius * 2 + 1;
constexpr int32_t kCellsPerNpc = kVisibleWidth * kVisibleWidth;
constexpr int32_t kWarmupTicks = 5;
constexpr int32_t kMeasuredTicks = 100;

struct Agent {
    int32_t x = 0;
    int32_t y = 0;
    int32_t goal_x = 0;
    int32_t goal_y = 0;
    uint8_t last_event = SENTIENCE_EVENT_NONE;
};

uint32_t mix32(uint32_t x) noexcept {
    x ^= x >> 16;
    x *= 0x7feb352du;
    x ^= x >> 15;
    x *= 0x846ca68bu;
    x ^= x >> 16;
    return x;
}

SentienceCellInput world_cell(int32_t x, int32_t y, int32_t px, int32_t py,
                              int32_t gx, int32_t gy) noexcept {
    SentienceCellInput cell{};
    cell.x = x;
    cell.y = y;
    cell.tile_type = SENTIENCE_TILE_EMPTY;
    cell.overlay = SENTIENCE_OVERLAY_NONE;
    cell.sign_source_id = -1;
    cell.gate_open = 1;
    const uint32_t key = mix32(static_cast<uint32_t>(x) * 0x9e3779b9u ^
                               static_cast<uint32_t>(y) * 0x85ebca6bu);
    if (x == 0 || y == 0 || x == kWorldSize - 1 || y == kWorldSize - 1) {
        cell.tile_type = SENTIENCE_TILE_WALL;
    } else if (key % 97u == 0u) {
        cell.tile_type = SENTIENCE_TILE_HAZARD;
        cell.hazard_damage = 5.0f;
    } else if (key % 61u == 0u) {
        cell.tile_type = SENTIENCE_TILE_CACHE;
    } else if (key % 13u == 0u) {
        cell.tile_type = SENTIENCE_TILE_WALL;
    }
    if ((x == px && y == py) || (x == gx && y == gy)) {
        cell.tile_type = (x == gx && y == gy) ? SENTIENCE_TILE_GOAL
                                               : SENTIENCE_TILE_EMPTY;
        cell.hazard_damage = 0.0f;
    }
    return cell;
}

void hash_bytes(uint64_t& hash, const void* data, size_t size) noexcept {
    const auto* bytes = static_cast<const uint8_t*>(data);
    for (size_t i = 0; i < size; ++i) {
        hash ^= bytes[i];
        hash *= 1099511628211ULL;
    }
}

template <typename T>
void hash_value(uint64_t& hash, const T& value) noexcept {
    hash_bytes(hash, &value, sizeof(value));
}

void hash_command(uint64_t& all, uint64_t& discrete, uint64_t& floats,
                  uint64_t& behavior, uint64_t& work,
                  const SentienceCommandOutput& out) noexcept {
    hash_value(all, out.action);
    hash_value(all, out.algorithm_used);
    hash_value(all, out.is_escaping_stuck);
    hash_value(all, out.info_loss);
    hash_value(all, out.target_x);
    hash_value(all, out.target_y);
    hash_value(all, out.has_target);
    hash_value(all, out.cached_fast_hit);
    hash_value(all, out.confidence);
    hash_value(all, out.stress);
    hash_value(all, out.uncertainty);
    hash_value(all, out.nodes_expanded);

    hash_value(discrete, out.action);
    hash_value(discrete, out.algorithm_used);
    hash_value(discrete, out.is_escaping_stuck);
    hash_value(discrete, out.info_loss);
    hash_value(discrete, out.target_x);
    hash_value(discrete, out.target_y);
    hash_value(discrete, out.has_target);
    hash_value(discrete, out.cached_fast_hit);
    hash_value(discrete, out.nodes_expanded);

    hash_value(floats, out.confidence);
    hash_value(floats, out.stress);
    hash_value(floats, out.uncertainty);

    hash_value(behavior, out.action);
    hash_value(behavior, out.algorithm_used);
    hash_value(behavior, out.is_escaping_stuck);
    hash_value(behavior, out.info_loss);
    hash_value(behavior, out.target_x);
    hash_value(behavior, out.target_y);
    hash_value(behavior, out.has_target);

    hash_value(work, out.cached_fast_hit);
    hash_value(work, out.nodes_expanded);
}

bool run_case(int32_t npc_count, bool cached_fast, float energy,
              uint64_t& all, uint64_t& discrete, uint64_t& floats,
              uint64_t& behavior, uint64_t& work) {
    const SentienceBudgetConfig config = sentience_default_config();
    std::vector<SentienceBrainHandle*> brains(static_cast<size_t>(npc_count), nullptr);
    std::vector<SentienceObservationInput> observations(static_cast<size_t>(npc_count));
    std::vector<SentienceCommandOutput> commands(static_cast<size_t>(npc_count));
    std::vector<Agent> agents(static_cast<size_t>(npc_count));
    std::vector<SentienceCellInput> cells(static_cast<size_t>(npc_count) * kCellsPerNpc);

    for (int32_t i = 0; i < npc_count; ++i) {
        Agent& agent = agents[static_cast<size_t>(i)];
        agent.x = 6 + (i * 17) % 52;
        agent.y = 6 + (i * 29) % 52;
        agent.goal_x = 6 + (i * 37 + 23) % 52;
        agent.goal_y = 6 + (i * 43 + 31) % 52;
        if (agent.goal_x == agent.x && agent.goal_y == agent.y) agent.goal_x = 59;
        brains[static_cast<size_t>(i)] =
            sentience_brain_create(static_cast<uint64_t>(1000 + i), 100.0f, &config);
        if (!brains[static_cast<size_t>(i)]) {
            for (auto* handle : brains) if (handle) sentience_brain_destroy(handle);
            return false;
        }
        SentienceObservationInput& obs = observations[static_cast<size_t>(i)];
        obs.visible_cell_count = kCellsPerNpc;
        obs.visible_cells = cells.data() + static_cast<size_t>(i) * kCellsPerNpc;
        obs.max_energy = 100.0f;
        obs.energy = energy;
        obs.has_goal = 1;
        obs.goal_x = agent.goal_x;
        obs.goal_y = agent.goal_y;
    }

    auto execute_tick = [&](int32_t step, bool hash_outputs) {
        for (int32_t i = 0; i < npc_count; ++i) {
            Agent& agent = agents[static_cast<size_t>(i)];
            SentienceObservationInput& obs = observations[static_cast<size_t>(i)];
            obs.step = step;
            obs.pos_x = agent.x;
            obs.pos_y = agent.y;
            obs.last_action_event = agent.last_event;
            obs.last_damage = 0.0f;
            obs.goal_x = agent.goal_x;
            obs.goal_y = agent.goal_y;
            SentienceCellInput* visible =
                cells.data() + static_cast<size_t>(i) * kCellsPerNpc;
            int32_t index = 0;
            for (int32_t dx = -kVisibleRadius; dx <= kVisibleRadius; ++dx) {
                for (int32_t dy = -kVisibleRadius; dy <= kVisibleRadius; ++dy) {
                    visible[index++] = world_cell(agent.x + dx, agent.y + dy,
                                                  agent.x, agent.y,
                                                  agent.goal_x, agent.goal_y);
                }
            }

            SentienceCommandOutput& out = commands[static_cast<size_t>(i)];
            if (cached_fast) sentience_brain_step_cached_fast(brains[static_cast<size_t>(i)], &obs, &out);
            else sentience_brain_step(brains[static_cast<size_t>(i)], &obs, &out);
            if (hash_outputs) hash_command(all, discrete, floats, behavior, work, out);

            if (out.has_target &&
                std::abs(out.target_x - agent.x) + std::abs(out.target_y - agent.y) == 1) {
                agent.x = out.target_x;
                agent.y = out.target_y;
                agent.last_event = SENTIENCE_EVENT_MOVED;
            } else {
                agent.last_event = SENTIENCE_EVENT_NONE;
            }
        }
    };

    for (int32_t t = 0; t < kWarmupTicks; ++t) execute_tick(t, false);
    for (int32_t t = 0; t < kMeasuredTicks; ++t)
        execute_tick(kWarmupTicks + t, true);

    for (auto* handle : brains) sentience_brain_destroy(handle);
    return true;
}
} // namespace

int main() {
    constexpr uint64_t kInitialHash = 1469598103934665603ULL;
    const int32_t npc_counts[] = {3, 200, 1000, 2000};
    const float energies[] = {60.0f, 85.0f};
    const bool cached_modes[] = {false, true};

    for (int32_t count : npc_counts) {
        for (bool cached : cached_modes) {
            for (float energy : energies) {
                uint64_t all = kInitialHash;
                uint64_t discrete = kInitialHash;
                uint64_t floats = kInitialHash;
                uint64_t behavior = kInitialHash;
                uint64_t work = kInitialHash;
                if (!run_case(count, cached, energy, all, discrete,
                              floats, behavior, work)) {
                    std::cerr << "FAIL: brain creation failed for npcs=" << count << "\n";
                    return 1;
                }
                std::cout << "npcs=" << count
                          << " mode=" << (cached ? "cached" : "full")
                          << " energy=" << static_cast<int>(energy)
                          << " all=" << std::hex << all
                          << " discrete=" << discrete
                          << " floats=" << floats
                          << " behavior=" << behavior
                          << " work=" << work << std::dec << "\n";
            }
        }
    }
    return 0;
}
