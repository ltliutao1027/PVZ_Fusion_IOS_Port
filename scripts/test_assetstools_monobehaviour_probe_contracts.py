#!/usr/bin/env python3
"""Guard the independent AssetsTools.NET/Cpp2IL MonoBehaviour probe."""
from pathlib import Path

root = Path("scripts/assetstools-monobehaviour-probe")
project = (root / "AssetToolsMonoBehaviourProbe.csproj").read_text(encoding="utf-8")
source = (root / "Program.cs").read_text(encoding="utf-8")
workflow = Path(".github/workflows/unity-assets-analysis.yml").read_text(encoding="utf-8")
validation = Path(".github/workflows/ios-port-validation.yml").read_text(encoding="utf-8")

assert 'AssetsTools.NET.Cpp2IL' in project
assert 'Version="3.0.6"' in project
assert 'new Cpp2IlTempGenerator(metadataPath, il2cppPath)' in source
assert 'InitializeCpp2IL()' in source and 'SetUnityVersion(' in source
assert 'Regex.Matches(version, @"\\d+")' in source
assert 'args[0] == "--preflight"' in source
assert 'manager.MonoTempGenerator' in source
reader_init = source.index('monoTempGenerator.InitializeCpp2IL()')
reader_assign = source.index('manager.MonoTempGenerator = monoTempGenerator')
reader_read = source.index('GetBaseField(assetsFileInstance, info)')
assert reader_init < reader_assign < reader_read
assert 'monoTempGenerator.SetUnityVersion(2022, 3, 62)' in source
assert 'LoadClassPackage(classPackagePath)' in source
assert 'LoadClassDatabaseFromPackage(assetsFileInstance.file.Metadata.UnityVersion)' in source
assert 'ClassDatabase?.FindAssetClassByID((int)AssetClassID.MonoBehaviour)' in source
assert 'GetBaseField returned null' in source
assert 'LoadBundleFile(bundlePath, true)' in source
assert 'LoadAssetsFileFromBundle(bundle, fileIndex, false)' in source
assert 'GetAssetsOfType(AssetClassID.MonoBehaviour)' in source
assert 'GetBaseField(assetsFileInstance, info)' in source
assert 'direct_component_mono_behaviours' in source
assert 'm_GameObject' in source and 'm_Script' in source
assert 'custom_field_object_count' in source
assert '["stack_trace"] = ex.StackTrace' in source
assert 'unmatched_targets' in source
assert 'Download pinned Unity class database package' in workflow
assert 'classdata.tpk' in workflow
assert '733ce5068834b098be601a3b842ad8f366b87486' in workflow
assert 'Read selected MonoBehaviours with AssetsTools.NET Cpp2IL' in workflow
assert 'unity-monobehaviour-assetstools-report.json' in workflow
assert 'Preflight AssetsTools.NET Cpp2IL metadata backend' in workflow
assert "steps.assetstools_cpp2il_preflight.outcome == 'success'" in workflow
assert 'unity-monobehaviour-assetstools-preflight.json' in workflow
assert 'dotnet build scripts/assetstools-monobehaviour-probe/AssetToolsMonoBehaviourProbe.csproj' in validation
assert 'field.Children.Select(SummarizeField).ToList()' in source
assert 'Nested child values are emitted recursively' in source
assert 'serialized field byte offsets are not exposed' in source
print("AssetsTools.NET MonoBehaviour probe contract checks passed.")
