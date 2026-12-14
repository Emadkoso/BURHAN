#include "../include/sentience_c_api.h"

#include <algorithm>
#include <chrono>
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
constexpr int32_t kMeasuredTicks = 200;
constexpr int32_t kRepetitions = 5;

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

double percentile(std::vector<double> values, double p) {
    std::sort(values.begin(), values.end());
    const size_t index = static_cast<size_t>(
        std::ceil(p * static_cast<double>(values.size()))) - 1;
    return values[std::min(index, values.size() - 1)];
}

bool run_case(int32_t npc_count, bool cached_fast, float energy,
              int32_t repetition, double& p50, double& p99, double& maximum) {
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

    auto execute_tick = [&](int32_t step) {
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
            if (cached_fast)
                sentience_brain_step_cached_fast(brains[static_cast<size_t>(i)], &obs, &out);
            else
                sentience_brain_step(brains[static_cast<size_t>(i)], &obs, &out);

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

    for (int32_t t = 0; t < kWarmupTicks; ++t) execute_tick(t);

    std::vector<double> frame_ms;
    frame_ms.reserve(kMeasuredTicks);
    for (int32_t t = 0; t < kMeasuredTicks; ++t) {
        const auto start = std::chrono::steady_clock::now();
        execute_tick(kWarmupTicks + t);
        const auto stop = std::chrono::steady_clock::now();
        frame_ms.push_back(std::chrono::duration<double, std::milli>(stop - start).count());
    }

    p50 = percentile(frame_ms, 0.50);
    p99 = percentile(frame_ms, 0.99);
    maximum = *std::max_element(frame_ms.begin(), frame_ms.end());

    for (auto* handle : brains) sentience_brain_destroy(handle);
    (void)repetition;
    return true;
}
} // namespace

int main() {
    const int32_t npc_counts[] = {3, 200, 1000, 2000};
    const float energies[] = {60.0f, 85.0f};
    const bool cached_modes[] = {false, true};

    std::cout << "npc_count,mode,energy,repetition,p50_frame_ms,p99_frame_ms,max_frame_ms\n";
    for (int32_t count : npc_counts) {
        for (bool cached : cached_modes) {
            for (float energy : energies) {
                for (int32_t rep = 0; rep < kRepetitions; ++rep) {
                    double p50 = 0.0, p99 = 0.0, maximum = 0.0;
                    if (!run_case(count, cached, energy, rep, p50, p99, maximum)) {
                        std::cerr << "FAIL: brain creation failed for NPC count " << count << "\n";
                        return 1;
                    }
                    std::cout << count << "," << (cached ? "cached" : "full") << ","
                              << static_cast<int>(energy) << "," << rep << ","
                              << std::fixed << std::setprecision(6)
                              << p50 << "," << p99 << "," << maximum << "\n";
                }
            }
        }
    }
    return 0;
}
