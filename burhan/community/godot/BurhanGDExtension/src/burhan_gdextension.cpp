#include "register_types.h"

#include "godot_cpp/core/defs.hpp"
#include "godot_cpp/godot.hpp"

using namespace godot;

extern "C" {
GDExtensionBool GDE_EXPORT burhan_gdext_init(
    GDExtensionInterfaceGetProcAddress get_proc_address,
    GDExtensionClassLibraryPtr library,
    GDExtensionInitialization* initialization)
{
    GDExtensionBinding::InitObject init_object(
        get_proc_address, library, initialization);
    init_object.register_initializer(initialize_burhan_module);
    init_object.register_terminator(uninitialize_burhan_module);
    init_object.set_minimum_library_initialization_level(
        MODULE_INITIALIZATION_LEVEL_SCENE);
    return init_object.init();
}
}
