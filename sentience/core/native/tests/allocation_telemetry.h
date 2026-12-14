#pragma once

#include <cstdint>

/*
 * Test-binary-only allocation telemetry.
 *
 * Counts scalar/array C++ operator-new calls on the current thread while
 * tracking is enabled. It does not intercept direct malloc calls; the native
 * core is separately audited for direct malloc/calloc/realloc use.
 */
extern "C" void sentience_alloc_tracking_begin() noexcept;
extern "C" uint64_t sentience_alloc_tracking_end() noexcept;
