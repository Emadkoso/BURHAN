#pragma once

#include "../../../../../burhan/core/native/include/burhan_c_api.h"

namespace burhan_godot {

class BurhanNativeAgentWrapper {
public:
    BurhanNativeAgentWrapper(uint64_t seed, float max_energy, bool lite_mode) {
        BurhanBudgetConfig cfg = burhan_default_config();
        cfg.lite_mode = lite_mode ? 1 : 0;
        handle_ = burhan_brain_create(seed, max_energy, &cfg);
    }

    ~BurhanNativeAgentWrapper() {
        if (handle_) {
            burhan_brain_destroy(handle_);
            handle_ = nullptr;
        }
    }

    BurhanCommandOutput step(const BurhanObservationInput& obs, bool use_cached_fast) {
        BurhanCommandOutput out{};
        if (!handle_) return out;
        if (use_cached_fast) {
            burhan_brain_step_cached_fast(handle_, &obs, &out);
        } else {
            burhan_brain_step(handle_, &obs, &out);
        }
        return out;
    }

    void reset(float max_energy, bool preserve_sources) {
        if (handle_) {
            burhan_brain_reset_episode(handle_, max_energy, preserve_sources ? 1 : 0);
        }
    }

private:
    BurhanBrainHandle* handle_ = nullptr;
};

} // namespace burhan_godot
