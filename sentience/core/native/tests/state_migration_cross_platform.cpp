#include "../src/sentience_core.hpp"

#include <algorithm>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <string>
#include <vector>

namespace {
constexpr size_t kCellCountOffset = 92;
constexpr size_t kCellRecordsOffset = 100;
constexpr size_t kCellRecordSize = 33;
constexpr int32_t kDecisionCases = 16;

SentienceBudgetConfig budget() {
    SentienceBudgetConfig cfg{};
    cfg.max_nodes_expanded_per_tick = 200;
    cfg.max_belief_updates_per_tick = 64;
    cfg.max_belief_size = 256;
    cfg.re_plan_interval = 5;
    cfg.local_uncertainty_radius = 5;
    cfg.lite_mode = 1;
    return cfg;
}

uint64_t read_u64_le(const std::vector<uint8_t>& bytes, size_t offset) {
    uint64_t value = 0;
    for (int i = 0; i < 8; ++i)
        value |= static_cast<uint64_t>(bytes.at(offset + static_cast<size_t>(i))) << (i * 8);
    return value;
}

void write_u32_le(std::vector<uint8_t>& bytes, size_t offset, uint32_t value) {
    for (int i = 0; i < 4; ++i)
        bytes.at(offset + static_cast<size_t>(i)) =
            static_cast<uint8_t>((value >> (i * 8)) & 0xffu);
}

std::vector<SentienceCellInput> fixture_cells(bool reverse_input) {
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
    if (reverse_input) std::reverse(cells.begin(), cells.end());
    return cells;
}

bool emit_legacy_v1(const std::string& path, bool reverse_records) {
    const auto cells = fixture_cells(false);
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

    sentience::BrainInstance brain(1234, 100.0f, budget());
    brain.observe(obs);
    std::vector<uint8_t> bytes;
    if (!brain.serialize_state(bytes) || bytes.size() < kCellRecordsOffset) return false;

    const uint64_t cell_count = read_u64_le(bytes, kCellCountOffset);
    const size_t record_bytes = static_cast<size_t>(cell_count) * kCellRecordSize;
    if (kCellRecordsOffset + record_bytes > bytes.size()) return false;

    // Reproduce two valid legacy-v1 files whose cell records were emitted in
    // different FlatCoordMap traversal orders. The payload schema is unchanged.
    if (reverse_records) {
        for (uint64_t i = 0; i < cell_count / 2; ++i) {
            const size_t left = kCellRecordsOffset + static_cast<size_t>(i) * kCellRecordSize;
            const size_t right = kCellRecordsOffset +
                static_cast<size_t>(cell_count - 1 - i) * kCellRecordSize;
            for (size_t b = 0; b < kCellRecordSize; ++b)
                std::swap(bytes[left + b], bytes[right + b]);
        }
    }
    write_u32_le(bytes, 0, 1u);

    std::ofstream out(path, std::ios::binary);
    if (!out) return false;
    out.write(reinterpret_cast<const char*>(bytes.data()),
              static_cast<std::streamsize>(bytes.size()));
    return static_cast<bool>(out);
}

bool read_file(const std::string& path, std::vector<uint8_t>& bytes) {
    std::ifstream in(path, std::ios::binary);
    if (!in) return false;
    bytes.assign(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
    return !bytes.empty();
}

uint64_t hash_value(uint64_t hash, uint64_t value) {
    for (int i = 0; i < 8; ++i) {
        hash ^= static_cast<uint8_t>((value >> (i * 8)) & 0xffu);
        hash *= 1099511628211ULL;
    }
    return hash;
}

bool same_command(const SentienceCommandOutput& a, const SentienceCommandOutput& b) {
    return a.action == b.action &&
        a.algorithm_used == b.algorithm_used &&
        a.is_escaping_stuck == b.is_escaping_stuck &&
        a.info_loss == b.info_loss &&
        a.target_x == b.target_x && a.target_y == b.target_y &&
        a.has_target == b.has_target &&
        a.cached_fast_hit == b.cached_fast_hit &&
        a.confidence == b.confidence &&
        a.stress == b.stress &&
        a.uncertainty == b.uncertainty &&
        a.nodes_expanded == b.nodes_expanded;
}

bool decision_fingerprint(const std::vector<uint8_t>& bytes, uint64_t& fingerprint) {
    sentience::BrainInstance brain(1234, 100.0f, budget());
    if (!brain.deserialize_state(bytes.data(), bytes.size())) return false;

    fingerprint = 1469598103934665603ULL;
    for (int32_t i = 0; i < kDecisionCases; ++i) {
        SentienceObservationInput obs{};
        obs.step = 10 + i;
        obs.pos_x = (i % 4) - 1;
        obs.pos_y = (i / 4) - 1;
        obs.energy = 55.0f + static_cast<float>((i * 7) % 40);
        obs.max_energy = 100.0f;
        obs.has_goal = 1;
        obs.goal_x = 12 + (i % 3);
        obs.goal_y = 12 - (i % 5);
        SentienceCommandOutput out{};
        brain.decide(obs, out);
        fingerprint = hash_value(fingerprint, out.action);
        fingerprint = hash_value(fingerprint, out.algorithm_used);
        fingerprint = hash_value(fingerprint, out.is_escaping_stuck);
        fingerprint = hash_value(fingerprint, out.info_loss);
        fingerprint = hash_value(fingerprint, static_cast<uint32_t>(out.target_x));
        fingerprint = hash_value(fingerprint, static_cast<uint32_t>(out.target_y));
        fingerprint = hash_value(fingerprint, out.has_target);
        fingerprint = hash_value(fingerprint, out.cached_fast_hit);
        fingerprint = hash_value(fingerprint, static_cast<uint32_t>(out.nodes_expanded));
        uint32_t bits = 0;
        std::memcpy(&bits, &out.confidence, sizeof(bits));
        fingerprint = hash_value(fingerprint, bits);
        std::memcpy(&bits, &out.stress, sizeof(bits));
        fingerprint = hash_value(fingerprint, bits);
        std::memcpy(&bits, &out.uncertainty, sizeof(bits));
        fingerprint = hash_value(fingerprint, bits);
    }
    return true;
}

bool verify(const std::string& first_path, const std::string& second_path) {
    std::vector<uint8_t> first, second;
    if (!read_file(first_path, first) || !read_file(second_path, second)) {
        std::cerr << "FAIL: could not read both v1 fixtures\n";
        return false;
    }
    if (first == second) {
        std::cerr << "FAIL: legacy fixture byte streams are not distinct\n";
        return false;
    }

    uint64_t first_fp = 0, second_fp = 0;
    if (!decision_fingerprint(first, first_fp) ||
        !decision_fingerprint(second, second_fp)) {
        std::cerr << "FAIL: v2 loader rejected a legacy v1 fixture\n";
        return false;
    }
    if (first_fp != second_fp) {
        std::cerr << "FAIL: 16/16 decisions differ after v1 migration\n";
        return false;
    }

    std::cout << "PASS: distinct legacy-v1 byte streams; "
              << kDecisionCases << "/" << kDecisionCases
              << " decisions match after migration; fingerprint="
              << std::hex << first_fp << std::dec << "\n";
    return true;
}
} // namespace

int main(int argc, char** argv) {
    if (argc == 4 && std::string(argv[1]) == "--emit") {
        const bool reverse = std::string(argv[3]) == "reverse";
        if (std::string(argv[3]) != "reverse" && std::string(argv[3]) != "forward") {
            std::cerr << "usage: --emit PATH forward|reverse\n";
            return 2;
        }
        if (!emit_legacy_v1(argv[2], reverse)) {
            std::cerr << "FAIL: could not emit legacy v1 fixture\n";
            return 3;
        }
        std::cout << "PASS: emitted legacy v1 fixture " << argv[2] << "\n";
        return 0;
    }
    if (argc == 4 && std::string(argv[1]) == "--verify")
        return verify(argv[2], argv[3]) ? 0 : 4;

    std::cerr << "usage: --emit PATH forward|reverse | --verify X86_FIXTURE ARM_FIXTURE\n";
    return 1;
}
