#include "allocation_telemetry.h"

#include <cstdlib>
#include <new>

namespace {
thread_local bool tracking_enabled = false;
thread_local uint64_t tracked_allocations = 0;
thread_local uint32_t current_site = SENTIENCE_ALLOC_UNKNOWN;
thread_local uint32_t site_stack[16]{};
thread_local uint32_t site_depth = 0;
thread_local uint64_t site_allocations[SENTIENCE_ALLOC_SITE_COUNT]{};
}

extern "C" void sentience_alloc_tracking_begin() noexcept {
    tracked_allocations = 0;
    current_site = SENTIENCE_ALLOC_UNKNOWN;
    site_depth = 0;
    for(uint32_t i=0;i<SENTIENCE_ALLOC_SITE_COUNT;++i) site_allocations[i]=0;
    tracking_enabled = true;
}

extern "C" uint64_t sentience_alloc_tracking_end() noexcept { tracking_enabled = false; return tracked_allocations; }
extern "C" void sentience_alloc_site_enter(uint32_t site) noexcept {
    if(site_depth<16){site_stack[site_depth++]=current_site;current_site=site<SENTIENCE_ALLOC_SITE_COUNT?site:SENTIENCE_ALLOC_UNKNOWN;}
}
extern "C" void sentience_alloc_site_leave() noexcept {
    current_site=site_depth?site_stack[--site_depth]:SENTIENCE_ALLOC_UNKNOWN;
}
extern "C" void sentience_alloc_tracking_get_site_counts(uint64_t* out,uint32_t count) noexcept {
    if (!out) return;
    const uint32_t n = count < SENTIENCE_ALLOC_SITE_COUNT ? count : SENTIENCE_ALLOC_SITE_COUNT;
    for (uint32_t i = 0; i < n; ++i) out[i] = site_allocations[i];
}

void* operator new(std::size_t size) {
    if (void* memory = std::malloc(size == 0 ? 1 : size)) {
        if (tracking_enabled) { ++tracked_allocations; ++site_allocations[current_site]; }
        return memory;
    }
    throw std::bad_alloc();
}

void* operator new[](std::size_t size) {
    if (void* memory = std::malloc(size == 0 ? 1 : size)) {
        if (tracking_enabled) { ++tracked_allocations; ++site_allocations[current_site]; }
        return memory;
    }
    throw std::bad_alloc();
}

void operator delete(void* memory) noexcept { std::free(memory); }
void operator delete[](void* memory) noexcept { std::free(memory); }
void operator delete(void* memory, std::size_t) noexcept { std::free(memory); }
void operator delete[](void* memory, std::size_t) noexcept { std::free(memory); }
