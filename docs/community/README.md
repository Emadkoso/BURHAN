# BURHAN Engine Integration Guides

BURHAN (formerly SENTIENCE) includes integration code and demonstrations for Unity and Godot. Legacy source paths and API identifiers may still use `sentience`.

## Integration status

| Engine | What exists | Evidence boundary |
|---|---|---|
| Unity | Unity package, runtime bridge, existing-NPC sample, portable C# lifecycle/snapshot tests | Owner-provided Unity 2021.3.45f1 screenshot shows a 15-NPC stress-test demo reporting 15/15 goals, 15/15 keys, and zero failures. This demonstrates that particular run; clean Editor/Play Mode and exported-player qualification still need retained reproducible artifacts. |
| Godot | GDExtension, GDScript bridge, demo project | Owner-provided Godot 4 screenshot shows a running three-NPC demo. The documented typed bridge is 2D-oriented (`Node2D` / `CharacterBody2D`); 3D support is not established. |
| Unreal | Community tutorial/source material | No UnrealBuildTool/UHT or runtime qualification is established. Source presence only. |

## Guides

- [Godot Existing-NPC Integration](GODOT_EXISTING_NPC_TUTORIAL.md)
- [Unreal source integration](UNREAL_EXISTING_NPC_TUTORIAL.md)

Unity setup and adapter instructions:
- [Unity Developer Onboarding](../UNITY_DEVELOPER_ONBOARDING.md)
- [Unity Quickstart](../UNITY_QUICKSTART.md)
- [Unity Existing-NPC Tutorial](../UNITY_EXISTING_NPC_TUTORIAL.md)

## العربية

توجد تكاملات وعروض تشغيل فعلية لـ Unity وGodot، لكن الأدلة الحالية لا تعني اعتماداً إنتاجياً شاملاً لكل الإصدارات والمنصات. عرض Unity المقدم يخص Unity 2021.3.45f1 واختبار 15 شخصية، وعرض Godot يثبت تشغيل العرض المصوّر فقط. مسار Godot الموثق حالياً ثنائي الأبعاد. Unreal ما زال شيفرة ومواداً إرشادية دون إثبات تشغيل داخل المحرك.
