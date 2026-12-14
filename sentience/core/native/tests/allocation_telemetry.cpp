#include "allocation_telemetry.h"

#include <cstdlib>
#include <new>

namespace {
thread_local bool tracking_enabled = false;
thread_local uint64_t tracked_allocations = 0;
}

extern "C" void sentience_alloc_tracking_begin() noexcept {
    tracked_allocations = 0;
    tracking_enabled = true;
}

extern "C" uint64_t sentience_alloc_tracking_end() noexcept {
    tracking_enabled = false;
    return tracked_allocations;
}

void* operator new(std::size_t size) {
    if (void* memory = std::malloc(size == 0 ? 1 : size)) {
        if (tracking_enabled) ++tracked_allocations;
        return memory;
    }
    throw std::bad_alloc();
}

void* operator new[](std::size_t size) {
    if (void* memory = std::malloc(size == 0 ? 1 : size)) {
        if (tracking_enabled) ++tracked_allocations;
        return memory;
    }
    throw std::bad_alloc();
}

void operator delete(void* memory) noexcept { std::free(memory); }
void operator delete[](void* memory) noexcept { std::free(memory); }
void operator delete(void* memory, std::size_t) noexcept { std::free(memory); }
void operator delete[](void* memory, std::size_t) noexcept { std::free(memory); }
