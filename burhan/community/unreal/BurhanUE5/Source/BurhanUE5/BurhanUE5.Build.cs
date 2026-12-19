using System.IO;
using UnrealBuildTool;

public class BurhanUE5 : ModuleRules
{
    public BurhanUE5(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = ModuleRules.PCHUsageMode.UseExplicitOrSharedPCHs;
        CppStandard = CppStandardVersion.Cpp17;
        PublicDefinitions.Add("BURHAN_EXPORTS=1");

        PublicDependencyModuleNames.AddRange(new string[] {
            "Core",
            "CoreUObject",
            "Engine"
        });

        string NativeRoot = Path.GetFullPath(Path.Combine(ModuleDirectory, "../../../../../core/native"));
        if (!Directory.Exists(Path.Combine(NativeRoot, "include")) ||
            !Directory.Exists(Path.Combine(NativeRoot, "src")))
        {
            NativeRoot = Path.GetFullPath(
                Path.Combine(ModuleDirectory, "../ThirdParty/burhan"));
        }
        if (!Directory.Exists(Path.Combine(NativeRoot, "include")) ||
            !Directory.Exists(Path.Combine(NativeRoot, "src")))
        {
            throw new BuildException(
                "BURHAN native sources were not found. Keep the repository core/native/ "
                + "directory at the expected relative path or copy it to "
                + "Source/ThirdParty/burhan.");
        }

        PublicIncludePaths.Add(Path.Combine(NativeRoot, "include"));
        PrivateIncludePaths.Add(Path.Combine(NativeRoot, "src"));
    }
}
