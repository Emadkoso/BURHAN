#include "../include/sentience_c_api.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <string>
#include <limits>
#include <numeric>
#include <vector>

namespace {
#if SENTIENCE_DISABLE_FMA
constexpr const char* kFmaMode = "off";
#else
constexpr const char* kFmaMode = "on";
#endif
#if SENTIENCE_DISABLE_ORDERING_FIXES
constexpr const char* kOrderingFixesMode = "off";
#else
constexpr const char* kOrderingFixesMode = "on";
#endif
using Clock = std::chrono::steady_clock;
constexpr int32_t kNpcCount = 2000;
constexpr int32_t kWorldSize = 64;
constexpr int32_t kRadius = 5;
constexpr int32_t kWidth = 2 * kRadius + 1;
constexpr int32_t kCellsPerNpc = kWidth * kWidth;
constexpr int32_t kWarmupCycles = 10;
constexpr int32_t kMeasuredCycles = 200;
constexpr double kFrameRateHz = 60.0;
constexpr double kFairnessThresholdMs = 200.0;
constexpr double kMaxFailureRatePct = 0.1; // Aggregate over-limit NPC update intervals.
constexpr double kMaxSameNpcStarvedPct = 25.0; // No single NPC may fail in >25% of its measured intervals.
constexpr double kMaxUniqueStarvedNpcsPct = 0.5; // At most 10 of 2000 NPCs may fail at least once.
constexpr int32_t kFairnessGapFrames = static_cast<int32_t>(kFairnessThresholdMs * kFrameRateHz / 1000.0);
// 5000 us over 12 frames and 2000 NPCs is 30.0 us/NPC; allow 0.5%
/// measurement/polling-granularity tolerance. Actual update gaps remain the
/// direct fairness gate; this is a normalized slice-cost acceptance threshold.
constexpr double kDerivedBrainPathThresholdUsPerNpc =
    (5000.0 * static_cast<double>(kFairnessGapFrames) /
     static_cast<double>(kNpcCount)) * 1.005;
#if SENTIENCE_DISABLE_FMA && !SENTIENCE_DISABLE_ORDERING_FIXES
// Boundary probes run on the primary candidate build only to avoid multiplying CI cost.
constexpr double kBudgetsUs[] = {3000.0, 4800.0, 5000.0, 5200.0, 8000.0};
#else
constexpr double kBudgetsUs[] = {3000.0, 5000.0, 8000.0};
#endif

struct Agent {
    int32_t x = 0, y = 0, gx = 0, gy = 0;
};

double ns_between(Clock::time_point a, Clock::time_point b) {
    return static_cast<double>(
        std::chrono::duration_cast<std::chrono::nanoseconds>(b - a).count());
}

bool fairness_gate_pass(double failure_rate_pct, double same_npc_starved_pct,
                        double unique_npcs_pct) noexcept {
    return failure_rate_pct <= kMaxFailureRatePct &&
           same_npc_starved_pct <= kMaxSameNpcStarvedPct &&
           unique_npcs_pct <= kMaxUniqueStarvedNpcsPct;
}

// CLI-only exit mapping; intentionally separate from SentienceStatus values.
int fairness_cli_exit_code(bool gate_passed) noexcept {
    return gate_passed ? 0 : 2;
}

double percentile(std::vector<double> values, double p) {
    if (values.empty()) return 0.0;
    std::sort(values.begin(), values.end());
    const size_t index = static_cast<size_t>(
        std::ceil(p * static_cast<double>(values.size()))) - 1;
    return values[std::min(index, values.size() - 1)];
}

uint32_t mix32(uint32_t x) noexcept {
    x ^= x >> 16; x *= 0x7feb352du;
    x ^= x >> 15; x *= 0x846ca68bu;
    x ^= x >> 16;
    return x;
}

SentienceCellInput make_cell(int32_t x, int32_t y, const Agent& a) {
    SentienceCellInput c{};
    c.x = x; c.y = y;
    c.tile_type = SENTIENCE_TILE_EMPTY;
    c.overlay = SENTIENCE_OVERLAY_NONE;
    c.sign_source_id = -1;
    c.gate_open = 1;
    const uint32_t h = mix32(static_cast<uint32_t>(x) * 0x9e3779b9u ^
                             static_cast<uint32_t>(y) * 0x85ebca6bu);
    if (x == 0 || y == 0 || x == kWorldSize - 1 || y == kWorldSize - 1)
        c.tile_type = SENTIENCE_TILE_WALL;
    else if (h % 97u == 0u) {
        c.tile_type = SENTIENCE_TILE_HAZARD;
        c.hazard_damage = 5.0f;
    } else if (h % 61u == 0u) c.tile_type = SENTIENCE_TILE_CACHE;
    else if (h % 13u == 0u) c.tile_type = SENTIENCE_TILE_WALL;
    if (x == a.x && y == a.y) {
        c.tile_type = SENTIENCE_TILE_EMPTY;
        c.hazard_damage = 0.0f;
    }
    if (x == a.gx && y == a.gy) c.tile_type = SENTIENCE_TILE_GOAL;
    return c;
}

struct Summary {
    double observe_us = 0, brain_us = 0, total_us = 0;
    double observe_us_per_npc = 0, brain_us_per_npc = 0, total_us_per_npc = 0;
    double p99_frame_us = 0, p99_overrun_us = 0, p99_overrun_pct = 0;
    double mean_npcs_per_frame = 0, p99_npcs_per_frame = 0;
    double frames_per_cycle = 0, update_hz = 0, max_update_gap_ms = 0;
    double max_update_gap_at_60fps_ms = 0;
    double worst_npc_gap_ms = 0;
    double same_npc_starved_pct = 0;
    double failure_rate_per_cycle_pct = 0;
    double failure_rate_unique_npcs_pct = 0;
    double p99_brain_path_us_per_npc = 0;
    double median_brain_path_us_per_npc = 0;
    double p99_over_median_ratio = 0;
    double p99_overrun_expected_us = 0;
    double p99_overrun_delta_us = 0;
    uint64_t p99_samples_count = 0;
    uint32_t worst_npc_id = 0;
    uint32_t failure_npc_count = 0;
    uint32_t starved_npcs_gt_20pct_count = 0;
    uint32_t starved_npcs_gt_50pct_count = 0;
    uint32_t starved_npcs_100pct_count = 0;
    bool failure_accounting_consistent = true;
    bool fairness_full_pass = true;
    bool fairness_cached_pass = true;
    bool fairness_gate_result = true;
    double p99_frame_ms = 0, max_frame_ms = 0;
};

bool run_case(double budget_us, bool cached, int repetition, Summary& s) {
    SentienceBudgetConfig config = sentience_default_config();
    std::vector<SentienceBrainHandle*> brains(kNpcCount, nullptr);
    std::vector<SentienceObservationInput> obs(kNpcCount);
    std::vector<SentienceCommandOutput> out(kNpcCount);
    std::vector<Agent> agents(kNpcCount);
    std::vector<SentienceCellInput> cells(static_cast<size_t>(kNpcCount) * kCellsPerNpc);
    std::vector<double> last_update_ns(kNpcCount, -1.0);
    std::vector<int64_t> last_update_frame(kNpcCount, -1);
    std::vector<double> max_gap_frames_per_npc(kNpcCount, 0.0);
    std::vector<uint32_t> gap_interval_count_per_npc(kNpcCount, 0);
    std::vector<uint32_t> failure_interval_count_per_npc(kNpcCount, 0);
    std::vector<double> slice_brain_us_per_npc;
    double max_gap_ns = 0.0;
    double max_gap_frames = 0.0;
    uint32_t worst_npc_id = 0;
    uint64_t total_gap_intervals = 0;
    uint64_t failure_gap_intervals = 0;
    int64_t measured_frame_sequence = 0;
    uint64_t total_updates = 0;
    std::vector<double> frame_ns, overrun_us, overrun_pct, npc_counts;
    uint64_t total_observe_ns = 0, total_brain_ns = 0;
    uint64_t total_frames = 0;

    for (int32_t i = 0; i < kNpcCount; ++i) {
        Agent& a = agents[static_cast<size_t>(i)];
        a.x = 6 + (i * 17) % 52; a.y = 6 + (i * 29) % 52;
        a.gx = 6 + (i * 37 + 23) % 52; a.gy = 6 + (i * 43 + 31) % 52;
        if (a.gx == a.x && a.gy == a.y) a.gx = 59;
        brains[static_cast<size_t>(i)] = sentience_brain_create(
            static_cast<uint64_t>(9000 + i), 100.0f, &config);
        if (!brains[static_cast<size_t>(i)]) {
            for (auto* b : brains) if (b) sentience_brain_destroy(b);
            return false;
        }
        auto& o = obs[static_cast<size_t>(i)];
        o.visible_cell_count = kCellsPerNpc;
        o.visible_cells = cells.data() + static_cast<size_t>(i) * kCellsPerNpc;
        o.max_energy = 100.0f; o.energy = 85.0f;
        o.has_goal = 1; o.goal_x = a.gx; o.goal_y = a.gy;
    }

    const int32_t total_cycles = kWarmupCycles + kMeasuredCycles;
    for (int32_t cycle = 0; cycle < total_cycles; ++cycle) {
        // Observation construction is deliberately outside the sliced brain loop.
        const auto observe_start = Clock::now();
        for (int32_t i = 0; i < kNpcCount; ++i) {
            Agent& a = agents[static_cast<size_t>(i)];
            auto& o = obs[static_cast<size_t>(i)];
            o.step = cycle; o.pos_x = a.x; o.pos_y = a.y;
            o.goal_x = a.gx; o.goal_y = a.gy;
            o.last_action_event = SENTIENCE_EVENT_NONE;
            o.last_damage = 0.0f;
            SentienceCellInput* visible =
                cells.data() + static_cast<size_t>(i) * kCellsPerNpc;
            int32_t n = 0;
            for (int32_t dx = -kRadius; dx <= kRadius; ++dx)
                for (int32_t dy = -kRadius; dy <= kRadius; ++dy)
                    visible[n++] = make_cell(a.x + dx, a.y + dy, a);
        }
        const auto observe_stop = Clock::now();
        const double observe_ns = ns_between(observe_start, observe_stop);
        if (cycle >= kWarmupCycles)
            total_observe_ns += static_cast<uint64_t>(observe_ns);

        int32_t cursor = 0;
        int32_t frames_this_cycle = 0;
        while (cursor != 0 || frames_this_cycle == 0) {
            const auto frame_start = Clock::now();
            const int32_t executed = sentience_brain_step_batch_sliced(
                brains.data(), obs.data(), out.data(), kNpcCount, &cursor,
                budget_us, cached ? 1 : 0);
            const auto frame_stop = Clock::now();
            const double elapsed_ns = ns_between(frame_start, frame_stop);
            const double elapsed_us = elapsed_ns / 1000.0;
            ++frames_this_cycle;
            ++total_frames;
            if (executed <= 0) {
                for (auto* b : brains) sentience_brain_destroy(b);
                return false;
            }

            if (cycle >= kWarmupCycles) {
                ++measured_frame_sequence;
                total_brain_ns += static_cast<uint64_t>(elapsed_ns);
                frame_ns.push_back(elapsed_ns);
                npc_counts.push_back(static_cast<double>(executed));
                // Per-slice normalized cost: p99 across slices, not isolated per-NPC instrumentation.
                slice_brain_us_per_npc.push_back(elapsed_us / static_cast<double>(executed));
                const double over = std::max(0.0, elapsed_us - budget_us);
                overrun_us.push_back(over);
                overrun_pct.push_back(over * 100.0 / budget_us);
                total_updates += static_cast<uint64_t>(executed);

                // The cursor defines exactly which contiguous NPC range was serviced.
                const int32_t start_idx = (cursor - executed + kNpcCount) % kNpcCount;
                const double update_time_ns =
                    static_cast<double>(std::chrono::duration_cast<std::chrono::nanoseconds>(
                        frame_stop.time_since_epoch()).count());
                for (int32_t k = 0; k < executed; ++k) {
                    const int32_t idx = (start_idx + k) % kNpcCount;
                    double& previous = last_update_ns[static_cast<size_t>(idx)];
                    if (previous >= 0.0)
                        max_gap_ns = std::max(max_gap_ns, update_time_ns - previous);
                    previous = update_time_ns;
                    int64_t& previous_frame = last_update_frame[static_cast<size_t>(idx)];
                    if (previous_frame >= 0) {
                        const double gap_frames =
                            static_cast<double>(measured_frame_sequence - previous_frame);
                        if (gap_frames > max_gap_frames) {
                            max_gap_frames = gap_frames;
                            worst_npc_id = static_cast<uint32_t>(idx);
                        }
                        max_gap_frames_per_npc[static_cast<size_t>(idx)] = std::max(
                            max_gap_frames_per_npc[static_cast<size_t>(idx)], gap_frames);
                        ++gap_interval_count_per_npc[static_cast<size_t>(idx)];
                        ++total_gap_intervals;
                        if (gap_frames > static_cast<double>(kFairnessGapFrames)) {
                            ++failure_interval_count_per_npc[static_cast<size_t>(idx)];
                            ++failure_gap_intervals;
                        }
                    }
                    previous_frame = measured_frame_sequence;
                }
            }
        }
        if (cycle >= kWarmupCycles)
            s.frames_per_cycle += static_cast<double>(frames_this_cycle);
    }

    const double measured_cycles = static_cast<double>(kMeasuredCycles);
    s.observe_us = static_cast<double>(total_observe_ns) / 1000.0 / measured_cycles;
    s.brain_us = static_cast<double>(total_brain_ns) / 1000.0 / measured_cycles;
    s.total_us = s.observe_us + s.brain_us;
    s.observe_us_per_npc = s.observe_us / static_cast<double>(kNpcCount);
    s.brain_us_per_npc = s.brain_us / static_cast<double>(kNpcCount);
    s.total_us_per_npc = s.total_us / static_cast<double>(kNpcCount);
    s.p99_frame_us = percentile(frame_ns, 0.99) / 1000.0;
    s.p99_brain_path_us_per_npc = percentile(slice_brain_us_per_npc, 0.99);
    s.median_brain_path_us_per_npc = percentile(slice_brain_us_per_npc, 0.50);
    s.p99_over_median_ratio = s.median_brain_path_us_per_npc > 0.0
        ? s.p99_brain_path_us_per_npc / s.median_brain_path_us_per_npc
        : std::numeric_limits<double>::infinity();
    s.p99_samples_count = static_cast<uint64_t>(slice_brain_us_per_npc.size());
    // Per-cycle rate is the aggregate percentage of NPC update intervals that exceeded
    // 12 frames; each NPC contributes one interval per completed measured cycle after its first sample.
    s.failure_npc_count = static_cast<uint32_t>(std::count_if(
        failure_interval_count_per_npc.begin(), failure_interval_count_per_npc.end(),
        [](uint32_t count) { return count > 0; }));
    // Unique rate counts each NPC once if any measured interval exceeded the threshold.
    s.failure_rate_per_cycle_pct = total_gap_intervals == 0 ? 0.0 :
        100.0 * static_cast<double>(failure_gap_intervals) / static_cast<double>(total_gap_intervals);
    s.failure_rate_unique_npcs_pct = 100.0 * static_cast<double>(s.failure_npc_count) /
                                     static_cast<double>(kNpcCount);
    uint64_t sum_per_npc_failures = 0;
    uint32_t recomputed_unique_npcs = 0;
    for (int32_t i = 0; i < kNpcCount; ++i) {
        const size_t idx = static_cast<size_t>(i);
        const uint32_t intervals = gap_interval_count_per_npc[idx];
        const uint32_t failures = failure_interval_count_per_npc[idx];
        sum_per_npc_failures += failures;
        if (failures > 0) ++recomputed_unique_npcs;
        if (intervals > 0) {
            const double npc_starved_pct = 100.0 * static_cast<double>(failures) /
                                           static_cast<double>(intervals);
            s.same_npc_starved_pct = std::max(s.same_npc_starved_pct, npc_starved_pct);
            if (npc_starved_pct > 20.0) ++s.starved_npcs_gt_20pct_count;
            if (npc_starved_pct > 50.0) ++s.starved_npcs_gt_50pct_count;
            if (failures == intervals) ++s.starved_npcs_100pct_count;
        }
    }
    s.failure_accounting_consistent =
        sum_per_npc_failures == failure_gap_intervals &&
        recomputed_unique_npcs == s.failure_npc_count &&
        total_gap_intervals == std::accumulate(gap_interval_count_per_npc.begin(),
                                               gap_interval_count_per_npc.end(), uint64_t{0});
    s.worst_npc_id = worst_npc_id;
    s.worst_npc_gap_ms = max_gap_frames * (1000.0 / kFrameRateHz);
    s.p99_overrun_us = percentile(overrun_us, 0.99);
    // Estimated allowance for one polling chunk. Checks occur every 8 NPCs;
    // this is a median-cost estimate, not a hard upper bound on per-NPC time.
    s.p99_overrun_expected_us = 8.0 * s.median_brain_path_us_per_npc;
    s.p99_overrun_delta_us = s.p99_overrun_us - s.p99_overrun_expected_us;
    s.p99_overrun_pct = percentile(overrun_pct, 0.99);
    s.mean_npcs_per_frame = static_cast<double>(total_updates) /
                            static_cast<double>(frame_ns.size());
    s.p99_npcs_per_frame = percentile(npc_counts, 0.99);
    s.frames_per_cycle /= measured_cycles;
    s.update_hz = kFrameRateHz / s.frames_per_cycle;
    s.max_update_gap_ms = max_gap_ns / 1.0e6;
    s.max_update_gap_at_60fps_ms = max_gap_frames * (1000.0 / kFrameRateHz);
    // Population gate: at most 0.1% of NPCs may exceed the 200 ms per-NPC update-gap limit.
    const bool fairness_pass = fairness_gate_pass(s.failure_rate_per_cycle_pct,
        s.same_npc_starved_pct, s.failure_rate_unique_npcs_pct) &&
        s.failure_accounting_consistent;
    s.fairness_gate_result = fairness_pass;
    s.fairness_full_pass = cached || budget_us != 5000.0 || fairness_pass;
    s.fairness_cached_pass = !cached || budget_us != 5000.0 || fairness_pass;
    s.p99_frame_ms = s.p99_frame_us / 1000.0;
    s.max_frame_ms = *std::max_element(frame_ns.begin(), frame_ns.end()) / 1.0e6;

    for (auto* b : brains) sentience_brain_destroy(b);
    (void)repetition;
    return true;
}
} // namespace

int main(int argc, char** argv) {
    if (argc == 2 && std::string(argv[1]) == "--self-test-fail-gate") {
        // Synthetic unit test: verifies the CLI failure mapping, not benchmark execution.
        const bool deliberately_failing_case = fairness_gate_pass(kMaxFailureRatePct + 0.001, 0.0, 0.0);
        if (deliberately_failing_case) return 1;
        std::cerr << "PASS: synthetic >0.1% population failure maps to CLI exit code 2\n";
        return fairness_cli_exit_code(false);
    }
    if (argc == 2 && std::string(argv[1]) == "--self-test-threshold-boundaries") {
        const bool just_below = fairness_gate_pass(kMaxFailureRatePct - 0.001, 0.0, 0.0);
        const bool just_above = fairness_gate_pass(kMaxFailureRatePct + 0.001, 0.0, 0.0);
        const bool starved_boundary_pass = fairness_gate_pass(0.0, 25.0, 0.5);
        const bool same_npc_boundary_fail = !fairness_gate_pass(0.0, 25.001, 0.0);
        const bool unique_npc_boundary_fail = !fairness_gate_pass(0.0, 0.0, 0.501);
        if (!just_below || just_above || !starved_boundary_pass ||
            !same_npc_boundary_fail || !unique_npc_boundary_fail) {
            std::cerr << "FAIL: fairness threshold boundary classification is inconsistent\\n";
            return 1;
        }
        std::cout << "PASS: aggregate <=0.1%, same-NPC <=25%, unique-NPC <=0.5% boundaries verified\\n";
        return 0;
    }
    if (argc == 2 && std::string(argv[1]) == "--self-test-real-fail-gate") {
        Summary real_case;
        if (!run_case(1.0, false, 0, real_case)) {
            std::cerr << "FAIL: real low-budget benchmark could not complete\n";
            return 1;
        }
        std::cout << "real_self_test_budget_us=1.000,max_update_gap_at_60fps_ms="
                  << real_case.max_update_gap_at_60fps_ms << ",failure_rate_per_cycle_pct="
                  << real_case.failure_rate_per_cycle_pct << ",failure_rate_unique_npcs_pct="
                  << real_case.failure_rate_unique_npcs_pct << ",same_npc_starved_pct="
                  << real_case.same_npc_starved_pct << ",accounting_consistent="
                  << (real_case.failure_accounting_consistent ? "true" : "false") << "\n";
        if (fairness_gate_pass(real_case.failure_rate_per_cycle_pct,
                real_case.same_npc_starved_pct, real_case.failure_rate_unique_npcs_pct) &&
            real_case.failure_accounting_consistent) {
            std::cerr << "FAIL: real 1 us / 200-cycle run unexpectedly passed 0.1% population gate\n";
            return 1;
        }
        std::cerr << "PASS: real 1 us / 200-cycle run exceeded the 0.1% population limit and returned CLI exit code 2\n";
        return fairness_cli_exit_code(false);
    }
    bool fairness_gate_failed = false;
    const char* runner_name_env = std::getenv("RUNNER_NAME");
    const char* runner_name = runner_name_env ? runner_name_env : "unknown";
    std::cout << "runner_name,npc_count,mode,budget_us,repetition,observe_setup_us_per_cycle,"
                 "brain_step_us_per_cycle,total_us_per_cycle,observe_setup_us_per_npc,"
                 "brain_path_us_per_npc,total_us_per_npc,p99_frame_us,p99_brain_path_us_per_npc,"
                 "p99_overrun_us,p99_overrun_expected_us,p99_overrun_delta_us,p99_overrun_pct,mean_npcs_per_frame,"
                 "p99_npcs_per_frame,frames_per_cycle,update_hz,max_update_gap_wall_ms,"
                 "max_update_gap_at_60fps_ms,worst_npc_id,worst_npc_gap_ms,same_npc_starved_pct,"
                 "failure_npc_count,starved_npcs_gt_20pct_count,starved_npcs_gt_50pct_count,starved_npcs_100pct_count,"
                 "failure_accounting_consistent,failure_rate_per_cycle_pct,failure_rate_unique_npcs_pct,"
                 "p99_samples_count,median_slice_brain_path_us_per_npc,p99_over_median_ratio,"
                 "derived_brain_path_threshold_us_per_npc,"
                 "fairness_gate_observed,fairness_gate_full_5000us,fairness_gate_cached_5000us,"
                 "compile_fma,compile_ordering_fixes,brain_path_ratio_to_threshold,brain_path_headroom_pct,p99_frame_ms,max_frame_ms\n";
    for (double budget : kBudgetsUs) {
        for (bool cached : {false, true}) {
            for (int rep = 0; rep < 5; ++rep) {
                Summary s;
                if (!run_case(budget, cached, rep, s)) {
                    std::cerr << "FAIL: could not complete sliced benchmark\n";
                    return 1;
                }
                if (budget == 5000.0 &&
                    ((cached && !s.fairness_cached_pass) ||
                     (!cached && !s.fairness_full_pass))) {
                    fairness_gate_failed = true;
                }
                std::cout << runner_name << "," << kNpcCount << "," << (cached ? "cached" : "full") << ","
                          << std::fixed << std::setprecision(3) << budget << "," << rep << ","
                          << s.observe_us << "," << s.brain_us << "," << s.total_us << ","
                          << s.observe_us_per_npc << "," << s.brain_us_per_npc << ","
                          << s.total_us_per_npc << "," << s.p99_frame_us << ","
                          << s.p99_brain_path_us_per_npc << "," << s.p99_overrun_us << ","
                          << s.p99_overrun_expected_us << "," << s.p99_overrun_delta_us << ","
                          << s.p99_overrun_pct << "," << s.mean_npcs_per_frame << ","
                          << s.p99_npcs_per_frame << "," << s.frames_per_cycle << ","
                          << s.update_hz << "," << s.max_update_gap_ms << ","
                          << s.max_update_gap_at_60fps_ms << ","
                          << s.worst_npc_id << "," << s.worst_npc_gap_ms << ","
                          << s.same_npc_starved_pct << "," << s.failure_npc_count << ","
                          << s.starved_npcs_gt_20pct_count << "," << s.starved_npcs_gt_50pct_count << ","
                          << s.starved_npcs_100pct_count << ","
                          << (s.failure_accounting_consistent ? "true" : "false") << ","
                          << s.failure_rate_per_cycle_pct << ","
                          << s.failure_rate_unique_npcs_pct << "," << s.p99_samples_count << ","
                          << s.median_brain_path_us_per_npc << "," << s.p99_over_median_ratio << ","
                          << kDerivedBrainPathThresholdUsPerNpc << ","
                          << (s.fairness_gate_result ? "PASS" : "FAIL") << ","
                          << (budget == 5000.0 && !cached ? (s.fairness_full_pass ? "PASS" : "FAIL") : "N/A") << ","
                          << (budget == 5000.0 && cached ? (s.fairness_cached_pass ? "PASS" : "FAIL") : "N/A") << ","
                          << kFmaMode << "," << kOrderingFixesMode << ","
                          << (budget == 5000.0 ? s.brain_us_per_npc / kDerivedBrainPathThresholdUsPerNpc : 0.0) << ","
                          << (budget == 5000.0 ? (kDerivedBrainPathThresholdUsPerNpc - s.brain_us_per_npc) * 100.0 / kDerivedBrainPathThresholdUsPerNpc : 0.0) << ","
                          << s.p99_frame_ms << "," << s.max_frame_ms << "\n";
            }
        }
    }
    if (fairness_gate_failed) {
        std::cerr << "FAIL: 200 ms fairness gate exceeded in Full or Cached at 5000 us\n";
        return fairness_cli_exit_code(false);
    }
    return fairness_cli_exit_code(true);
}
