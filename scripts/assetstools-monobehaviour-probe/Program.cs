using System.Text.Json;
using AssetsTools.NET;
using AssetsTools.NET.Extra;
using AssetsTools.NET.Cpp2IL;

if (args.Length == 5 && args[0] == "--preflight")
{
    var metadata = args[1];
    var binary = args[2];
    var version = args[3];
    var reportPath = args[4];
    var status = "failed";
    string? error = null;
    try
    {
        if (!File.Exists(metadata) || !File.Exists(binary))
            throw new FileNotFoundException("IL2CPP metadata or binary input is missing");
        var versionParts = System.Text.RegularExpressions.Regex.Matches(version, @"\d+")
            .Select(match => int.Parse(match.Value)).ToArray();
        if (versionParts.Length < 3)
            throw new ArgumentException("Unity version must contain major, minor, and patch numbers");
        var generator = new Cpp2IlTempGenerator(metadata, binary);
        try
        {
            generator.SetUnityVersion(versionParts[0], versionParts[1], versionParts[2]);
            generator.InitializeCpp2IL();
            status = "passed";
        }
        finally
        {
            generator.Dispose();
        }
    }
    catch (Exception ex)
    {
        error = ex.GetType().Name + ": " + ex.Message;
    }

    var preflightReport = new
    {
        reader = "AssetsTools.NET.Cpp2IL",
        package_version = "3.0.6",
        unity_version = version,
        metadata_bytes = File.Exists(metadata) ? new FileInfo(metadata).Length : 0,
        il2cpp_binary_bytes = File.Exists(binary) ? new FileInfo(binary).Length : 0,
        status,
        error
    };
    Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(reportPath))!);
    File.WriteAllText(reportPath, JsonSerializer.Serialize(preflightReport, new JsonSerializerOptions { WriteIndented = true }));
    Console.WriteLine(JsonSerializer.Serialize(preflightReport));
    return status == "passed" ? 0 : 1;
}

if (args.Length != 7)
{
    Console.Error.WriteLine("Usage: <bundle> <global-metadata.dat> <libil2cpp.so> <raw-object-report.json> <output-report.json> <classdata.tpk> <scene-serialized-object-report.json>");
    return 2;
}

var bundlePath = args[0];
var metadataPath = args[1];
var il2cppPath = args[2];
var inventoryPath = args[3];
var outputPath = args[4];
var classPackagePath = args[5];
var sceneReportPath = args[6];

foreach (var required in new[] { bundlePath, metadataPath, il2cppPath, inventoryPath, classPackagePath, sceneReportPath })
{
    if (!File.Exists(required))
        throw new FileNotFoundException("Required probe input is missing", required);
}

using var inventoryDocument = JsonDocument.Parse(File.ReadAllText(inventoryPath));
var inventory = inventoryDocument.RootElement.GetProperty("direct_component_mono_behaviours");
var targetsByFile = new Dictionary<string, HashSet<long>>(StringComparer.OrdinalIgnoreCase);
var identityByKey = new Dictionary<string, JsonElement>(StringComparer.OrdinalIgnoreCase);
var targetCount = 0;
var sceneTargetKeys = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

foreach (var row in inventory.EnumerateArray())
{
    var fileName = Path.GetFileName(row.GetProperty("assets_file").GetString() ?? "");
    var pathId = long.Parse(row.GetProperty("path_id").GetString() ?? "0");
    if (!targetsByFile.TryGetValue(fileName, out var ids))
    {
        ids = new HashSet<long>();
        targetsByFile[fileName] = ids;
    }
    ids.Add(pathId);
    identityByKey[$"{fileName}|{pathId}"] = row;
    targetCount++;
}

// Include scene-local MonoBehaviours from level0/level1; the original inventory
// covers resources.assets only, so scene components were previously never decoded.
using (var sceneDocument = JsonDocument.Parse(File.ReadAllText(sceneReportPath)))
{
    var scenes = sceneDocument.RootElement.GetProperty("scenes");
    foreach (var scene in scenes.EnumerateObject())
    {
        foreach (var row in scene.Value.GetProperty("objects").EnumerateArray())
        {
            if (!row.TryGetProperty("type", out var typeElement) || typeElement.GetString() != "MonoBehaviour")
                continue;
            var fileName = Path.GetFileName(row.GetProperty("serialized_file").GetString() ?? scene.Name);
            var pathId = row.GetProperty("path_id").GetInt64();
            if (!targetsByFile.TryGetValue(fileName, out var ids))
            {
                ids = new HashSet<long>();
                targetsByFile[fileName] = ids;
            }
            ids.Add(pathId);
            sceneTargetKeys.Add($"{fileName}|{pathId}");
        }
    }
    targetCount += sceneTargetKeys.Count;
}

var results = new List<Dictionary<string, object?>>();
var errors = new List<Dictionary<string, object?>>();
var matchedKeys = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
var manager = new AssetsManager
{
    UseMonoTemplateFieldCache = true,
    UseTemplateFieldCache = true
};

// AssetsTools.NET uses its own Cpp2IL-backed template generator. This does not
// call UnityPy or TypeTreeGeneratorAPI and is intentionally limited to the
// direct MonoBehaviour inventory already selected by the Python analyzer.
var monoTempGenerator = new Cpp2IlTempGenerator(metadataPath, il2cppPath);
monoTempGenerator.SetUnityVersion(2022, 3, 62);
monoTempGenerator.InitializeCpp2IL();
manager.MonoTempGenerator = monoTempGenerator;

// GetBaseField needs a base MonoBehaviour template when the bundle omits a usable TypeTree.
// Cpp2IL only adds script-specific fields; it does not replace the Unity class database.
manager.LoadClassPackage(classPackagePath);
var bundle = manager.LoadBundleFile(bundlePath, true);
var bundleNames = bundle.file.GetAllFileNames();

for (var fileIndex = 0; fileIndex < bundleNames.Count; fileIndex++)
{
    var bundleEntryName = bundleNames[fileIndex];
    var normalizedName = Path.GetFileName(bundleEntryName);
    if (!targetsByFile.TryGetValue(normalizedName, out var targetIds))
        continue;

    try
    {
        var assetsFileInstance = manager.LoadAssetsFileFromBundle(bundle, fileIndex, false);
        manager.LoadClassDatabaseFromPackage(assetsFileInstance.file.Metadata.UnityVersion);
        if (manager.ClassDatabase?.FindAssetClassByID((int)AssetClassID.MonoBehaviour) == null)
            throw new InvalidDataException($"Class database has no MonoBehaviour template for Unity {assetsFileInstance.file.Metadata.UnityVersion}");
        foreach (var info in assetsFileInstance.file.GetAssetsOfType(AssetClassID.MonoBehaviour))
        {
            var pathId = info.PathId;
            if (!targetIds.Contains(pathId))
                continue;

            var key = $"{normalizedName}|{pathId}";
            matchedKeys.Add(key);
            try
            {
                var root = manager.GetBaseField(assetsFileInstance, info);
                if (root == null)
                    throw new InvalidDataException($"GetBaseField returned null for {key}; TypeTree and class database template are unavailable");
                var fields = root.Children.Select(SummarizeField).ToList();
                var customFields = fields
                    .Where(field => !new[] { "m_GameObject", "m_Enabled", "m_Script", "m_Name" }
                        .Contains((string)field["name"]!, StringComparer.Ordinal))
                    .ToList();

                object? identity = null;
                if (identityByKey.TryGetValue(key, out var identityRow) &&
                    identityRow.TryGetProperty("script", out var scriptElement) &&
                    scriptElement.ValueKind == JsonValueKind.Object)
                {
                    identity = new
                    {
                        className = scriptElement.TryGetProperty("m_ClassName", out var className) ? className.GetString() : null,
                        namespaceName = scriptElement.TryGetProperty("m_Namespace", out var namespaceName) ? namespaceName.GetString() : null,
                        assemblyName = scriptElement.TryGetProperty("m_AssemblyName", out var assemblyName) ? assemblyName.GetString() : null
                    };
                }

                results.Add(new Dictionary<string, object?>
                {
                    ["assets_file"] = normalizedName,
                    ["path_id"] = pathId.ToString(),
                    ["script"] = identity,
                    ["status"] = "read",
                    ["field_count"] = fields.Count,
                    ["custom_field_count"] = customFields.Count,
                    ["fields"] = fields,
                    ["custom_fields"] = customFields
                });
            }
            catch (Exception ex)
            {
                errors.Add(new Dictionary<string, object?>
                {
                    ["assets_file"] = normalizedName,
                    ["path_id"] = pathId.ToString(),
                    ["error"] = ex.GetType().Name + ": " + ex.Message,
                    ["stack_trace"] = ex.StackTrace
                });
            }
        }
    }
    catch (Exception ex)
    {
        errors.Add(new Dictionary<string, object?>
        {
            ["assets_file"] = normalizedName,
            ["error"] = ex.GetType().Name + ": " + ex.Message
        });
    }
}

var unmatched = new List<string>();
foreach (var pair in targetsByFile)
{
    foreach (var pathId in pair.Value)
    {
        var key = $"{pair.Key}|{pathId}";
        if (!matchedKeys.Contains(key))
            unmatched.Add(key);
    }
}

var report = new Dictionary<string, object?>
{
    ["reader"] = "AssetsTools.NET.Cpp2IL",
    ["package_version"] = "3.0.6",
    ["bundle_entry_count"] = bundleNames.Count,
    ["target_inventory_count"] = targetCount,
    ["matched_target_count"] = matchedKeys.Count,
    ["successful_read_count"] = results.Count,
    ["scene_target_count"] = sceneTargetKeys.Count,
    ["scene_matched_count"] = sceneTargetKeys.Count(matchedKeys.Contains),
    ["scene_successful_read_count"] = results.Count(item => sceneTargetKeys.Contains($"{item["assets_file"]}|{item["path_id"]}")),
    ["scene_custom_field_object_count"] = results.Count(item => sceneTargetKeys.Contains($"{item["assets_file"]}|{item["path_id"]}") && (int)item["custom_field_count"]! > 0),
    ["custom_field_object_count"] = results.Count(item => (int)item["custom_field_count"]! > 0),
    ["error_count"] = errors.Count,
    ["unmatched_target_count"] = unmatched.Count,
    ["unmatched_targets"] = unmatched,
    ["objects"] = results,
    ["errors"] = errors,
    ["limitations"] = new[]
    {
        "This is an independent AssetsTools.NET/Cpp2IL reader, not a Unity Editor or Unity Test Runner execution.",
        "Nested child values are emitted recursively, including PPtr members, but serialized field byte offsets are not exposed by this probe.",
        "A generated field template and a successful byte read do not alone prove semantic correctness; compare representative field values and object byte bounds before bulk acceptance."
    }
};

Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outputPath))!);
File.WriteAllText(outputPath, JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }));
Console.WriteLine(JsonSerializer.Serialize(new
{
    reader = report["reader"],
    bundleEntries = bundleNames.Count,
    targets = targetCount,
    matched = matchedKeys.Count,
    read = results.Count,
    customFieldObjects = report["custom_field_object_count"],
    errors = errors.Count,
    unmatched = unmatched.Count,
    output = outputPath
}));
return 0;

static Dictionary<string, object?> SummarizeField(AssetTypeValueField field)
{
    var result = new Dictionary<string, object?>
    {
        ["name"] = field.TemplateField.Name,
        ["type"] = field.TemplateField.Type,
        ["child_count"] = field.Children.Count
    };

    if (field.Children.Count == 0 && field.Value != null &&
        field.Value.ValueType != AssetValueType.ByteArray &&
        field.Value.ValueType != AssetValueType.ManagedReferencesRegistry)
    {
        try { result["value"] = field.Value.AsString; }
        catch { result["value"] = null; }
    }
    else if (field.Value?.ValueType == AssetValueType.ByteArray)
    {
        try { result["byte_array_length"] = field.Value.AsByteArray.Length; }
        catch { }
    }

    if (field.Children.Count > 0)
    {
        // Preserve nested serialized values (not just child names). This is
        // essential for Vector/Color structs and PPtr m_FileID/m_PathID links.
        result["children"] = field.Children.Select(SummarizeField).ToList();
    }

    return result;
}
