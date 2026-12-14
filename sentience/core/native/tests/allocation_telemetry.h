#pragma once

#include <cstdint>

/*
 * Test-binary-only allocation telemetry.
 *
 * Counts scalar/array C++ operator-new calls on the current thread while
 * tracking is enabled. It does not intercept direct malloc calls; the native
 * core is separately audited for direct malloc/calloc/realloc use.
 */
enum SentienceAllocSite : uint32_t { SENTIENCE_ALLOC_UNKNOWN=0, SENTIENCE_ALLOC_BELIEF_MAP=1, SENTIENCE_ALLOC_SOURCE_TRUST=2, SENTIENCE_ALLOC_CONSOLIDATE_SCRATCH=3, SENTIENCE_ALLOC_SEARCH_SLOTS=4, SENTIENCE_ALLOC_OPEN_HEAP=5, SENTIENCE_ALLOC_BFS_QUEUE=6, SENTIENCE_ALLOC_CACHED_PATH=7, SENTIENCE_ALLOC_SITE_COUNT=8 };
extern "C" void sentience_alloc_tracking_begin() noexcept;
extern "C" uint64_t sentience_alloc_tracking_end() noexcept;
extern "C" void sentience_alloc_site_enter(uint32_t site) noexcept;
extern "C" void sentience_alloc_site_leave() noexcept;
extern "C" void sentience_alloc_tracking_get_site_counts(uint64_t* out, uint32_t count) noexcept;
