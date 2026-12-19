#include "register_types.h"

#include "godot_cpp/core/class_db.hpp"
#include "burhan_npc_adapter.h"

using namespace godot;

void initialize_burhan_module(ModuleInitializationLevel p_level)
{
    if (p_level != MODULE_INITIALIZATION_LEVEL_SCENE) {
        return;
    }
    ClassDB::register_class<BurhanNpcAdapter>();
}

void uninitialize_burhan_module(ModuleInitializationLevel p_level)
{
    (void)p_level;
}
