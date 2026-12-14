#include "../include/sentience_c_api.h"
#include "allocation_telemetry.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <ctime>
#include <chrono>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

#if defined(__unix__) || defined(__APPLE__)
#include <sys/resource.h>
#endif

namespace {

constexpr int32_t kWorldSize = 64;
constexpr int32_t kVisibleRadius = 5;
constexpr int32_t kVisibleWidth = kVisibleRadius * 2 + 1;
constexpr int32_t kCellsPerNpc = kVisibleWidth * kVisibleWidth;
constexpr int32_t kWarmupTicks = 5;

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
        cell.tile_type = (x == gx && y == gy) ? SENTIENCE_TILE_GOAL : SENTIENCE_TILE_EMPTY;
        cell.hazard_damage = 0.0f;
    }
    return cell;
}

double percentile(std::vector<double> values, double p) {
    if (values.empty()) return 0.0;
    std::sort(values.begin(), values.end());
    const double rank = (p / 100.0) * static_cast<double>(values.size() - 1);
    const size_t lo = static_cast<size_t>(std::floor(rank));
    const size_t hi = static_cast<size_t>(std::ceil(rank));
    const double fraction = rank - static_cast<double>(lo);
    return values[lo] + (values[hi] - values[lo]) * fraction;
}

uint64_t append_u64_hash(uint64_t hash, uint64_t value) noexcept {
    for (int i = 0; i < 8; ++i) {
        hash ^= static_cast<uint8_t>((value >> (i * 8)) & 0xFFu);
        hash *= 1099511628211ULL;
    }
    return hash;
}

double max_rss_bytes() noexcept {
#if defined(__unix__) || defined(__APPLE__)
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage) != 0) return -1.0;
#if defined(__APPLE__)
    return static_cast<double>(usage.ru_maxrss);
#else
    return static_cast<double>(usage.ru_maxrss) * 1024.0;
#endif
#else
    return -1.0;
#endif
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

void hash_command(uint64_t& hash, uint64_t& discrete_hash,
                  uint64_t& float_hash, uint64_t& confidence_hash,
                  uint64_t& stress_hash, uint64_t& uncertainty_hash,
                  uint64_t& behavior_hash, uint64_t& work_hash,
                  const SentienceCommandOutput& out) noexcept {
    hash_value(hash, out.action);
    hash_value(hash, out.algorithm_used);
    hash_value(hash, out.is_escaping_stuck);
    hash_value(hash, out.info_loss);
    hash_value(hash, out.target_x);
    hash_value(hash, out.target_y);
    hash_value(hash, out.has_target);
    hash_value(hash, out.cached_fast_hit);
    hash_value(hash, out.confidence);
    hash_value(hash, out.stress);
    hash_value(hash, out.uncertainty);
    hash_value(hash, out.nodes_expanded);

    hash_value(discrete_hash, out.action);
    hash_value(discrete_hash, out.algorithm_used);
    hash_value(discrete_hash, out.is_escaping_stuck);
    hash_value(discrete_hash, out.info_loss);
    hash_value(discrete_hash, out.target_x);
    hash_value(discrete_hash, out.target_y);
    hash_value(discrete_hash, out.has_target);
    hash_value(discrete_hash, out.cached_fast_hit);
    hash_value(discrete_hash, out.nodes_expanded);

    hash_value(behavior_hash, out.action);
    hash_value(behavior_hash, out.algorithm_used);
    hash_value(behavior_hash, out.is_escaping_stuck);
    hash_value(behavior_hash, out.info_loss);
    hash_value(behavior_hash, out.target_x);
    hash_value(behavior_hash, out.target_y);
    hash_value(behavior_hash, out.has_target);
    hash_value(work_hash, out.cached_fast_hit);
    hash_value(work_hash, out.nodes_expanded);

    hash_value(float_hash, out.confidence);
    hash_value(float_hash, out.stress);
    hash_value(float_hash, out.uncertainty);
    hash_value(confidence_hash, out.confidence);
    hash_value(stress_hash, out.stress);
    hash_value(uncertainty_hash, out.uncertainty);
    /* tick_time_ms is intentionally excluded: wall-clock timing is not deterministic. */
}

bool parse_float(const char* value, float& out) {
    if (!value || !*value) return false;
    char* end = nullptr;
    const float parsed = std::strtof(value, &end);
    if (!end || *end != '\0' || !std::isfinite(parsed) || parsed < 0.0f) return false;
    out = parsed;
    return true;
}

bool parse_int(const char* value, int32_t& out) {
    if (!value || !*value) return false;
    char* end = nullptr;
    const long parsed = std::strtol(value, &end, 10);
    if (!end || *end != '\0' || parsed <= 0 ||
        parsed > static_cast<long>(std::numeric_limits<int32_t>::max())) return false;
    out = static_cast<int32_t>(parsed);
    return true;
}

} // namespace

int main(int argc, char** argv) {
    int32_t npc_count = 3;
    int32_t ticks = 100;
    float scenario_energy = 60.0f;
    bool cached_fast = false;

    for (int i = 1; i < argc; ++i) {
        const std::string arg(argv[i]);
        if (arg == "--npcs" && i + 1 < argc) {
            if (!parse_int(argv[++i], npc_count)) return 2;
        } else if (arg == "--ticks" && i + 1 < argc) {
            if (!parse_int(argv[++i], ticks)) return 2;
        } else if (arg == "--energy" && i + 1 < argc) {
            if (!parse_float(argv[++i], scenario_energy)) return 2;
        } else if (arg == "--mode" && i + 1 < argc) {
            const std::string mode(argv[++i]);
            if (mode == "cached") cached_fast = true;
            else if (mode == "full") cached_fast = false;
            else return 2;
        } else {
            std::cerr << "Usage: native_baseline_runner --npcs N --ticks N --mode full|cached --energy 60|85\n";
            return 2;
        }
    }

    if (npc_count > 2000 || ticks > 10000) {
        std::cerr << "This baseline runner is bounded to 2,000 NPCs and 10,000 ticks.\\n";
        return 2;
    }

    /* Prove the test-binary counter observes a known C++ allocation. */
    sentience_alloc_tracking_begin();
    void* telemetry_probe = ::operator new(8);
    const uint64_t telemetry_probe_count = sentience_alloc_tracking_end();
    ::operator delete(telemetry_probe);
    if (telemetry_probe_count != 1) {
        std::cerr << "Allocation telemetry self-check failed: expected 1, got "
                  << telemetry_probe_count << "\\n";
        return 4;
    }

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
            for (SentienceBrainHandle* handle : brains) sentience_brain_destroy(handle);
            std::cerr << "Failed to create NPC brain at index " << i << "\n";
            return 3;
        }

        SentienceObservationInput& obs = observations[static_cast<size_t>(i)];
        obs.visible_cell_count = kCellsPerNpc;
        obs.visible_cells = cells.data() + static_cast<size_t>(i) * kCellsPerNpc;
        obs.max_energy = 100.0f;
        obs.energy = scenario_energy; /* Scenario A=60 (cache-target gate); Scenario B=85 (fast-path eligible). */
        obs.has_goal = 1;
        obs.goal_x = agent.goal_x;
        obs.goal_y = agent.goal_y;
    }

    auto prepare_observations = [&](int32_t step) {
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
            SentienceCellInput* visible = cells.data() + static_cast<size_t>(i) * kCellsPerNpc;
            int32_t index = 0;
            for (int32_t dx = -kVisibleRadius; dx <= kVisibleRadius; ++dx) {
                for (int32_t dy = -kVisibleRadius; dy <= kVisibleRadius; ++dy) {
                    visible[index++] = world_cell(agent.x + dx, agent.y + dy,
                                                   agent.x, agent.y,
                                                   agent.goal_x, agent.goal_y);
                }
            }
        }
    };

    uint64_t allocation_site_totals[SENTIENCE_ALLOC_SITE_COUNT]{};

    auto execute_tick = [&](int32_t step, bool measure_allocations,
                            uint64_t* allocation_sum, uint64_t* allocation_max,
                            uint64_t* allocation_tick_calls, uint64_t* cached_fast_hits,
                            uint64_t* hash, uint64_t* discrete_hash, uint64_t* float_hash,
                            uint64_t* confidence_hash, uint64_t* stress_hash,
                            uint64_t* uncertainty_hash, uint64_t* behavior_hash,
                            uint64_t* work_hash) {
        prepare_observations(step);
        for (int32_t i = 0; i < npc_count; ++i) {
            SentienceBrainHandle* brain = brains[static_cast<size_t>(i)];
            SentienceObservationInput& obs = observations[static_cast<size_t>(i)];
            SentienceCommandOutput& out = commands[static_cast<size_t>(i)];

            if (measure_allocations) sentience_alloc_tracking_begin();
            if (cached_fast) sentience_brain_step_cached_fast(brain, &obs, &out);
            else sentience_brain_step(brain, &obs, &out);
            const uint64_t allocations =
                measure_allocations ? sentience_alloc_tracking_end() : 0;
            uint64_t allocation_sites[SENTIENCE_ALLOC_SITE_COUNT]{};
            if(measure_allocations) sentience_alloc_tracking_get_site_counts(allocation_sites,SENTIENCE_ALLOC_SITE_COUNT);

            if (measure_allocations) {
                *allocation_sum += allocations;
                *allocation_max = std::max(*allocation_max, allocations);
                if (allocations > 0) ++(*allocation_tick_calls);
                for(uint32_t site=0;site<SENTIENCE_ALLOC_SITE_COUNT;++site) allocation_site_totals[site]+=allocation_sites[site];
            }
            if (cached_fast_hits && out.cached_fast_hit) ++(*cached_fast_hits);
            if (hash && discrete_hash && float_hash && confidence_hash &&
                stress_hash && uncertainty_hash && behavior_hash && work_hash) {
                hash_command(*hash, *discrete_hash, *float_hash,
                             *confidence_hash, *stress_hash, *uncertainty_hash,
                             *behavior_hash, *work_hash, out);
            }

            Agent& agent = agents[static_cast<size_t>(i)];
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

    for (int32_t t = 0; t < kWarmupTicks; ++t) {
        execute_tick(t, false, nullptr, nullptr, nullptr, nullptr, nullptr,
                     nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr);
    }

    for (SentienceBrainHandle* brain : brains) {
        sentience_brain_reset_cache_miss_counters(brain);
    }

    const double rss_before = max_rss_bytes();
    std::vector<double> decision_latencies;
    std::vector<double> frame_latencies;
    decision_latencies.reserve(static_cast<size_t>(npc_count) * ticks);
    frame_latencies.reserve(static_cast<size_t>(ticks));

    uint64_t allocations_total = 0;
    uint64_t allocations_max = 0;
    uint64_t allocating_tick_calls = 0;
    const char* allocation_site_names[SENTIENCE_ALLOC_SITE_COUNT]={"unknown","belief_map","source_trust","consolidate_scratch","search_slots","open_heap","bfs_queue","cached_path"};
    uint64_t cached_fast_hits = 0;
    uint64_t parity_hash = 1469598103934665603ULL;
    uint64_t discrete_parity_hash = 1469598103934665603ULL;
    uint64_t float_parity_hash = 1469598103934665603ULL;
    uint64_t confidence_parity_hash = 1469598103934665603ULL;
    uint64_t stress_parity_hash = 1469598103934665603ULL;
    uint64_t uncertainty_parity_hash = 1469598103934665603ULL;
    uint64_t behavior_parity_hash = 1469598103934665603ULL;
    uint64_t work_parity_hash = 1469598103934665603ULL;

    const std::clock_t cpu_start = std::clock();
    for (int32_t t = 0; t < ticks; ++t) {
        const auto frame_start = std::chrono::steady_clock::now();
        execute_tick(kWarmupTicks + t, true, &allocations_total,
                     &allocations_max, &allocating_tick_calls, &cached_fast_hits,
                     &parity_hash, &discrete_parity_hash, &float_parity_hash,
                     &confidence_parity_hash, &stress_parity_hash,
                     &uncertainty_parity_hash, &behavior_parity_hash,
                     &work_parity_hash);
        const auto frame_end = std::chrono::steady_clock::now();
        frame_latencies.push_back(std::chrono::duration<double, std::milli>(
            frame_end - frame_start).count());
        for (const SentienceCommandOutput& command : commands) {
            decision_latencies.push_back(command.tick_time_ms);
        }
    }
    const std::clock_t cpu_end = std::clock();
    const double cpu_seconds = static_cast<double>(cpu_end - cpu_start) /
                               static_cast<double>(CLOCKS_PER_SEC);
    const double rss_after = max_rss_bytes();

    SentienceBrainStats final_stats{};
    sentience_brain_get_stats(brains.front(), &final_stats);
    SentienceCacheMissCounters cache_diag{};
    SentienceFmaPathCoverage fma_path_coverage{};
    for (SentienceBrainHandle* brain : brains) {
        SentienceFmaPathCoverage one{};
        sentience_brain_get_fma_path_coverage(brain, &one);
        fma_path_coverage.cell_cost_calls_entry += one.cell_cost_calls_entry;
        fma_path_coverage.cell_cost_early_return += one.cell_cost_early_return;
        fma_path_coverage.cell_cost_full_compute += one.cell_cost_full_compute;
        fma_path_coverage.consolidate_calls_entry += one.consolidate_calls_entry;
        fma_path_coverage.consolidate_cells_processed += one.consolidate_cells_processed;
    }
    cache_diag.first_update_unknown_ratio_bits = 1469598103934665603ULL;
    cache_diag.first_update_uncertainty_raw_bits = 1469598103934665603ULL;
    cache_diag.first_update_uncertainty_final_bits = 1469598103934665603ULL;
    cache_diag.first_update_energy_ratio_bits = 1469598103934665603ULL;
    cache_diag.first_update_damage_ratio_bits = 1469598103934665603ULL;
    cache_diag.first_update_stress_delta_bits = 1469598103934665603ULL;
    cache_diag.first_update_stress_final_bits = 1469598103934665603ULL;
    cache_diag.first_update_prediction_error_bits = 1469598103934665603ULL;
    cache_diag.first_update_last_damage_bits = 1469598103934665603ULL;
    cache_diag.first_update_stress_before_bits = 1469598103934665603ULL;
    cache_diag.first_update_last_event = 1469598103934665603ULL;
    std::vector<double> belief_cell_counts;
    std::vector<double> belief_map_capacity_slots;
    std::vector<double> belief_map_allocated_bytes;
    std::vector<double> estimated_brain_memory_bytes;
    uint64_t belief_map_allocated_bytes_total = 0;
    uint64_t belief_map_entry_size_bytes = 0;
    belief_cell_counts.reserve(static_cast<size_t>(npc_count));
    belief_map_capacity_slots.reserve(static_cast<size_t>(npc_count));
    belief_map_allocated_bytes.reserve(static_cast<size_t>(npc_count));
    estimated_brain_memory_bytes.reserve(static_cast<size_t>(npc_count));
    for (SentienceBrainHandle* brain : brains) {
        SentienceBrainStats one_stats{};
        sentience_brain_get_stats(brain, &one_stats);
        belief_cell_counts.push_back(static_cast<double>(one_stats.belief_cell_count));
        SentienceBeliefMapStats map_stats{};
        sentience_brain_get_belief_map_stats(brain, &map_stats);
        belief_map_capacity_slots.push_back(static_cast<double>(map_stats.capacity_slots));
        belief_map_allocated_bytes.push_back(static_cast<double>(map_stats.allocated_bytes));
        belief_map_allocated_bytes_total += map_stats.allocated_bytes;
        belief_map_entry_size_bytes = map_stats.entry_size_bytes;
        estimated_brain_memory_bytes.push_back(static_cast<double>(one_stats.estimated_memory_bytes));
        SentienceCacheMissCounters one{};
        sentience_brain_get_cache_miss_counters(brain, &one);
        cache_diag.total_calls += one.total_calls;
        cache_diag.hit_fast_path += one.hit_fast_path;
        cache_diag.miss_no_cache += one.miss_no_cache;
        cache_diag.miss_energy_low_with_cache += one.miss_energy_low_with_cache;
        cache_diag.miss_observation_changed += one.miss_observation_changed;
        cache_diag.miss_boundary_changed += one.miss_boundary_changed;
        cache_diag.miss_short_path += one.miss_short_path;
        cache_diag.miss_npc_not_on_path += one.miss_npc_not_on_path;
        cache_diag.miss_cannot_advance += one.miss_cannot_advance;
        cache_diag.replan_interval_due += one.replan_interval_due;
        cache_diag.try_cached_fast_calls_entry += one.try_cached_fast_calls_entry;
        cache_diag.try_cached_fast_calls_from_plan += one.try_cached_fast_calls_from_plan;
        cache_diag.try_cached_fast_calls_from_step_cached_fast += one.try_cached_fast_calls_from_step_cached_fast;
        cache_diag.miss_observation_goal_or_event += one.miss_observation_goal_or_event;
        cache_diag.miss_observation_energy_threshold += one.miss_observation_energy_threshold;
        cache_diag.miss_observation_new_relevant_cell += one.miss_observation_new_relevant_cell;
        cache_diag.miss_observation_known_cell_changed += one.miss_observation_known_cell_changed;
        cache_diag.miss_observation_other += one.miss_observation_other;
        cache_diag.miss_observation_goal_or_event_from_plan += one.miss_observation_goal_or_event_from_plan;
        cache_diag.miss_observation_energy_threshold_from_plan += one.miss_observation_energy_threshold_from_plan;
        cache_diag.miss_observation_new_relevant_cell_from_plan += one.miss_observation_new_relevant_cell_from_plan;
        cache_diag.miss_observation_known_cell_changed_from_plan += one.miss_observation_known_cell_changed_from_plan;
        cache_diag.miss_observation_other_from_plan += one.miss_observation_other_from_plan;
        cache_diag.miss_observation_goal_or_event_from_step_cached_fast += one.miss_observation_goal_or_event_from_step_cached_fast;
        cache_diag.miss_observation_energy_threshold_from_step_cached_fast += one.miss_observation_energy_threshold_from_step_cached_fast;
        cache_diag.miss_observation_new_relevant_cell_from_step_cached_fast += one.miss_observation_new_relevant_cell_from_step_cached_fast;
        cache_diag.miss_observation_known_cell_changed_from_step_cached_fast += one.miss_observation_known_cell_changed_from_step_cached_fast;
        cache_diag.miss_observation_other_from_step_cached_fast += one.miss_observation_other_from_step_cached_fast;
        cache_diag.try_cached_fast_plan_hit += one.try_cached_fast_plan_hit;
        cache_diag.try_cached_fast_plan_miss_boundary_changed += one.try_cached_fast_plan_miss_boundary_changed;
        cache_diag.try_cached_fast_plan_miss_short_path += one.try_cached_fast_plan_miss_short_path;
        cache_diag.try_cached_fast_plan_miss_npc_not_on_path += one.try_cached_fast_plan_miss_npc_not_on_path;
        cache_diag.try_cached_fast_plan_miss_cannot_advance += one.try_cached_fast_plan_miss_cannot_advance;
        cache_diag.try_cached_fast_plan_miss_path_exhausted += one.try_cached_fast_plan_miss_path_exhausted;
        cache_diag.try_cached_fast_plan_miss_next_not_passable += one.try_cached_fast_plan_miss_next_not_passable;
        cache_diag.try_cached_fast_plan_miss_next_blacklisted += one.try_cached_fast_plan_miss_next_blacklisted;
        cache_diag.try_cached_fast_step_hit += one.try_cached_fast_step_hit;
        cache_diag.try_cached_fast_step_miss_boundary_changed += one.try_cached_fast_step_miss_boundary_changed;
        cache_diag.try_cached_fast_step_miss_short_path += one.try_cached_fast_step_miss_short_path;
        cache_diag.try_cached_fast_step_miss_npc_not_on_path += one.try_cached_fast_step_miss_npc_not_on_path;
        cache_diag.try_cached_fast_step_miss_cannot_advance += one.try_cached_fast_step_miss_cannot_advance;
        cache_diag.try_cached_fast_step_miss_path_exhausted += one.try_cached_fast_step_miss_path_exhausted;
        cache_diag.try_cached_fast_step_miss_next_not_passable += one.try_cached_fast_step_miss_next_not_passable;
        cache_diag.try_cached_fast_step_miss_next_blacklisted += one.try_cached_fast_step_miss_next_blacklisted;
        cache_diag.stress_op_add += one.stress_op_add;
        cache_diag.stress_op_sub += one.stress_op_sub;
        cache_diag.stress_op_mul += one.stress_op_mul;
        cache_diag.stress_op_div += one.stress_op_div;
        cache_diag.stress_op_minmax += one.stress_op_minmax;
        cache_diag.stress_op_clamp += one.stress_op_clamp;
        cache_diag.uncertainty_op_add += one.uncertainty_op_add;
        cache_diag.uncertainty_op_mul += one.uncertainty_op_mul;
        cache_diag.uncertainty_op_div += one.uncertainty_op_div;
        cache_diag.uncertainty_op_clamp += one.uncertainty_op_clamp;
        cache_diag.first_update_unknown_ratio_bits = append_u64_hash(cache_diag.first_update_unknown_ratio_bits, one.first_update_unknown_ratio_bits);
        cache_diag.first_update_uncertainty_raw_bits = append_u64_hash(cache_diag.first_update_uncertainty_raw_bits, one.first_update_uncertainty_raw_bits);
        cache_diag.first_update_uncertainty_final_bits = append_u64_hash(cache_diag.first_update_uncertainty_final_bits, one.first_update_uncertainty_final_bits);
        cache_diag.first_update_energy_ratio_bits = append_u64_hash(cache_diag.first_update_energy_ratio_bits, one.first_update_energy_ratio_bits);
        cache_diag.first_update_damage_ratio_bits = append_u64_hash(cache_diag.first_update_damage_ratio_bits, one.first_update_damage_ratio_bits);
        cache_diag.first_update_stress_delta_bits = append_u64_hash(cache_diag.first_update_stress_delta_bits, one.first_update_stress_delta_bits);
        cache_diag.first_update_stress_final_bits = append_u64_hash(cache_diag.first_update_stress_final_bits, one.first_update_stress_final_bits);
        cache_diag.first_update_prediction_error_bits = append_u64_hash(cache_diag.first_update_prediction_error_bits, one.first_update_prediction_error_bits);
        cache_diag.first_update_last_damage_bits = append_u64_hash(cache_diag.first_update_last_damage_bits, one.first_update_last_damage_bits);
        cache_diag.first_update_stress_before_bits = append_u64_hash(cache_diag.first_update_stress_before_bits, one.first_update_stress_before_bits);
        cache_diag.first_update_last_event = append_u64_hash(cache_diag.first_update_last_event, one.first_update_last_event);
    }

    std::cout << std::fixed << std::setprecision(6)
              << "{"
              << "\"npcs\":" << npc_count << ","
              << "\"ticks\":" << ticks << ","
              << "\"mode\":\"" << (cached_fast ? "cached" : "full") << "\","
              << "\"scenario_energy\":" << scenario_energy << ","
              << "\"scene_width\":" << kWorldSize << ","
              << "\"visible_radius\":" << kVisibleRadius << ","
              << "\"visible_cells_per_npc\":" << kCellsPerNpc << ","
              << "\"decision_latency_ms\":{"
              << "\"p50\":" << percentile(decision_latencies, 50.0) << ","
              << "\"p95\":" << percentile(decision_latencies, 95.0) << ","
              << "\"p99\":" << percentile(decision_latencies, 99.0) << "},"
              << "\"frame_latency_ms\":{"
              << "\"p50\":" << percentile(frame_latencies, 50.0) << ","
              << "\"p95\":" << percentile(frame_latencies, 95.0) << ","
              << "\"p99\":" << percentile(frame_latencies, 99.0) << "},"
              << "\"cpu_seconds\":" << cpu_seconds << ","
              << "\"rss_before_high_water_bytes\":" << rss_before << ","
              << "\"rss_after_high_water_bytes\":" << rss_after << ","
              << "\"rss_high_water_delta_bytes\":" << (rss_after >= 0.0 && rss_before >= 0.0 ? rss_after - rss_before : -1.0) << ","
              << "\"cached_fast_hits\":" << cached_fast_hits << ","
              << "\"cached_fast_hit_rate\":" << (static_cast<double>(cached_fast_hits) / static_cast<double>(npc_count * ticks)) << ","
              << "\"cache_miss_diagnostics\":{"
              << "\"total_calls\":" << cache_diag.total_calls << ","
              << "\"hit_fast_path\":" << cache_diag.hit_fast_path << ","
              << "\"miss_no_cache\":" << cache_diag.miss_no_cache << ","
              << "\"miss_energy_low_with_cache\":" << cache_diag.miss_energy_low_with_cache << ","
              << "\"miss_observation_changed\":" << cache_diag.miss_observation_changed << ","
              << "\"miss_observation_goal_or_event\":" << cache_diag.miss_observation_goal_or_event << ","
              << "\"miss_observation_energy_threshold\":" << cache_diag.miss_observation_energy_threshold << ","
              << "\"miss_observation_new_relevant_cell\":" << cache_diag.miss_observation_new_relevant_cell << ","
              << "\"miss_observation_known_cell_changed\":" << cache_diag.miss_observation_known_cell_changed << ","
              << "\"miss_observation_other\":" << cache_diag.miss_observation_other << ","
              << "\"observation_reason_by_entry_point\":{"
              << "\"plan\":{"
              << "\"goal_or_event\":" << cache_diag.miss_observation_goal_or_event_from_plan << ","
              << "\"energy_threshold\":" << cache_diag.miss_observation_energy_threshold_from_plan << ","
              << "\"new_relevant_cell\":" << cache_diag.miss_observation_new_relevant_cell_from_plan << ","
              << "\"known_cell_changed\":" << cache_diag.miss_observation_known_cell_changed_from_plan << ","
              << "\"other\":" << cache_diag.miss_observation_other_from_plan << "},"
              << "\"step_cached_fast\":{"
              << "\"goal_or_event\":" << cache_diag.miss_observation_goal_or_event_from_step_cached_fast << ","
              << "\"energy_threshold\":" << cache_diag.miss_observation_energy_threshold_from_step_cached_fast << ","
              << "\"new_relevant_cell\":" << cache_diag.miss_observation_new_relevant_cell_from_step_cached_fast << ","
              << "\"known_cell_changed\":" << cache_diag.miss_observation_known_cell_changed_from_step_cached_fast << ","
              << "\"other\":" << cache_diag.miss_observation_other_from_step_cached_fast << "}},"
              << "\"try_cached_fast_outcomes_by_entry_point\":{"
              << "\"plan\":{"
              << "\"hit\":" << cache_diag.try_cached_fast_plan_hit << ","
              << "\"miss_boundary_changed\":" << cache_diag.try_cached_fast_plan_miss_boundary_changed << ","
              << "\"miss_short_path\":" << cache_diag.try_cached_fast_plan_miss_short_path << ","
              << "\"miss_npc_not_on_path\":" << cache_diag.try_cached_fast_plan_miss_npc_not_on_path << ","
              << "\"miss_cannot_advance\":" << cache_diag.try_cached_fast_plan_miss_cannot_advance << ","
              << "\"miss_path_exhausted\":" << cache_diag.try_cached_fast_plan_miss_path_exhausted << ","
              << "\"miss_next_not_passable\":" << cache_diag.try_cached_fast_plan_miss_next_not_passable << ","
              << "\"miss_next_blacklisted\":" << cache_diag.try_cached_fast_plan_miss_next_blacklisted << "},"
              << "\"step_cached_fast\":{"
              << "\"hit\":" << cache_diag.try_cached_fast_step_hit << ","
              << "\"miss_boundary_changed\":" << cache_diag.try_cached_fast_step_miss_boundary_changed << ","
              << "\"miss_short_path\":" << cache_diag.try_cached_fast_step_miss_short_path << ","
              << "\"miss_npc_not_on_path\":" << cache_diag.try_cached_fast_step_miss_npc_not_on_path << ","
              << "\"miss_cannot_advance\":" << cache_diag.try_cached_fast_step_miss_cannot_advance << ","
              << "\"miss_path_exhausted\":" << cache_diag.try_cached_fast_step_miss_path_exhausted << ","
              << "\"miss_next_not_passable\":" << cache_diag.try_cached_fast_step_miss_next_not_passable << ","
              << "\"miss_next_blacklisted\":" << cache_diag.try_cached_fast_step_miss_next_blacklisted << "}},"
              << "\"first_measured_observation_step\":" << kWarmupTicks << ","
              << "\"first_measured_update_float_fingerprint_hashes\":{"
              << "\"unknown_ratio\":\"" << std::hex << cache_diag.first_update_unknown_ratio_bits << "\","
              << "\"uncertainty_raw\":\"" << cache_diag.first_update_uncertainty_raw_bits << "\","
              << "\"uncertainty_final\":\"" << cache_diag.first_update_uncertainty_final_bits << "\","
              << "\"energy_ratio\":\"" << cache_diag.first_update_energy_ratio_bits << "\","
              << "\"damage_ratio\":\"" << cache_diag.first_update_damage_ratio_bits << "\","
              << "\"stress_delta\":\"" << cache_diag.first_update_stress_delta_bits << "\","
              << "\"stress_final\":\"" << cache_diag.first_update_stress_final_bits << "\","
              << "\"prediction_error\":\"" << cache_diag.first_update_prediction_error_bits << "\","
              << "\"last_damage\":\"" << cache_diag.first_update_last_damage_bits << "\","
              << "\"stress_before\":\"" << cache_diag.first_update_stress_before_bits << "\","
              << "\"last_event\":\"" << cache_diag.first_update_last_event << std::dec << "\"},"
              << "\"numeric_op_diagnostics\":{"
              << "\"stress\":{"
              << "\"add\":" << cache_diag.stress_op_add << ","
              << "\"sub\":" << cache_diag.stress_op_sub << ","
              << "\"mul\":" << cache_diag.stress_op_mul << ","
              << "\"div\":" << cache_diag.stress_op_div << ","
              << "\"minmax\":" << cache_diag.stress_op_minmax << ","
              << "\"clamp\":" << cache_diag.stress_op_clamp << "},"
              << "\"uncertainty\":{"
              << "\"add\":" << cache_diag.uncertainty_op_add << ","
              << "\"mul\":" << cache_diag.uncertainty_op_mul << ","
              << "\"div\":" << cache_diag.uncertainty_op_div << ","
              << "\"clamp\":" << cache_diag.uncertainty_op_clamp << "}},"
              << "\"miss_boundary_changed\":" << cache_diag.miss_boundary_changed << ","
              << "\"miss_short_path\":" << cache_diag.miss_short_path << ","
              << "\"miss_npc_not_on_path\":" << cache_diag.miss_npc_not_on_path << ","
              << "\"miss_cannot_advance\":" << cache_diag.miss_cannot_advance << ","
              << "\"replan_interval_due\":" << cache_diag.replan_interval_due << ","
              << "\"try_cached_fast_calls_entry\":" << cache_diag.try_cached_fast_calls_entry << ","
              << "\"try_cached_fast_calls_from_plan\":" << cache_diag.try_cached_fast_calls_from_plan << ","
              << "\"try_cached_fast_calls_from_step_cached_fast\":" << cache_diag.try_cached_fast_calls_from_step_cached_fast << "},"
              << "\"fma_path_coverage\":{"
              << "\"cell_cost_calls_entry\":" << fma_path_coverage.cell_cost_calls_entry << ","
              << "\"cell_cost_early_return\":" << fma_path_coverage.cell_cost_early_return << ","
              << "\"cell_cost_full_compute\":" << fma_path_coverage.cell_cost_full_compute << ","
              << "\"consolidate_calls_entry\":" << fma_path_coverage.consolidate_calls_entry << ","
              << "\"consolidate_cells_processed\":" << fma_path_coverage.consolidate_cells_processed << "},"
              << "\"allocation_telemetry\":{"
              << "\"operator_new_calls\":" << allocations_total << ","
              << "\"npc_steps_with_allocations\":" << allocating_tick_calls << ","
              << "\"max_operator_new_calls_per_npc_step\":" << allocations_max << ","
              << "\"scope\":\"current-thread scalar/array operator new; direct malloc is not intercepted\"},";
    std::cout << "\"allocation_site_counts\":{";
    for(uint32_t site=0;site<SENTIENCE_ALLOC_SITE_COUNT;++site){if(site)std::cout<<",";std::cout<<"\""<<allocation_site_names[site]<<"\":"<<allocation_site_totals[site];}
    std::cout << "},"
              << "\"parity_hash\":\"" << std::hex << parity_hash << "\","
              << "\"discrete_parity_hash\":\"" << discrete_parity_hash << "\","
              << "\"float_parity_hash\":\"" << float_parity_hash << "\","
              << "\"confidence_parity_hash\":\"" << confidence_parity_hash << "\","
              << "\"stress_parity_hash\":\"" << stress_parity_hash << "\","
              << "\"uncertainty_parity_hash\":\"" << uncertainty_parity_hash << "\","
              << "\"behavior_parity_hash\":\"" << behavior_parity_hash << "\","
              << "\"work_parity_hash\":\"" << work_parity_hash << std::dec << "\","
              << "\"compiler\":\"" << __VERSION__ << "\","
              << "\"final_belief_cell_count\":" << final_stats.belief_cell_count << ","
              << "\"belief_cells_per_npc\":{"
              << "\"p50\":" << percentile(belief_cell_counts, 50.0) << ","
              << "\"p95\":" << percentile(belief_cell_counts, 95.0) << ","
              << "\"p99\":" << percentile(belief_cell_counts, 99.0) << ","
              << "\"max\":" << *std::max_element(belief_cell_counts.begin(), belief_cell_counts.end()) << "},"
              << "\"belief_map_capacity_slots_per_npc\":{"
              << "\"p50\":" << percentile(belief_map_capacity_slots, 50.0) << ","
              << "\"p95\":" << percentile(belief_map_capacity_slots, 95.0) << ","
              << "\"p99\":" << percentile(belief_map_capacity_slots, 99.0) << ","
              << "\"max\":" << *std::max_element(belief_map_capacity_slots.begin(), belief_map_capacity_slots.end()) << "},"
              << "\"belief_map_allocated_bytes_per_npc\":{"
              << "\"p50\":" << percentile(belief_map_allocated_bytes, 50.0) << ","
              << "\"p95\":" << percentile(belief_map_allocated_bytes, 95.0) << ","
              << "\"p99\":" << percentile(belief_map_allocated_bytes, 99.0) << ","
              << "\"max\":" << *std::max_element(belief_map_allocated_bytes.begin(), belief_map_allocated_bytes.end()) << "},"
              << "\"belief_map_entry_size_bytes\":" << belief_map_entry_size_bytes << ","
              << "\"belief_map_allocated_bytes_total\":" << belief_map_allocated_bytes_total << ","
              << "\"reported_stats_estimated_memory_bytes_per_npc\":{"
              << "\"p50\":" << percentile(estimated_brain_memory_bytes, 50.0) << ","
              << "\"p95\":" << percentile(estimated_brain_memory_bytes, 95.0) << ","
              << "\"p99\":" << percentile(estimated_brain_memory_bytes, 99.0) << ","
              << "\"max\":" << *std::max_element(estimated_brain_memory_bytes.begin(), estimated_brain_memory_bytes.end()) << "}"
              << "}\n";

    for (SentienceBrainHandle* handle : brains) sentience_brain_destroy(handle);
    return 0;
}
