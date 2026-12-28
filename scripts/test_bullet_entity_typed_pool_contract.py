from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
backend=(ROOT/"ios-port/Assets/Scripts/Core/PVZBulletEntityTypedPoolBackend.cs").read_text()
host=(ROOT/"ios-port/Assets/Scripts/Core/PVZBulletEntityRuntimeHost.cs").read_text()
factory=(ROOT/"ios-port/Assets/Scripts/Core/PVZBulletEntityFactory.cs").read_text()
checks={
"factory backend":"IPVZBulletEntityFactoryBackend" in backend,
"per-type pools":"Dictionary<int, Stack<PVZBulletEntityRuntimeHost>>" in backend,
"prefab mappings":"PrefabEntry[] prefabEntries" in backend,
"capacity 10":"defaultCapacity = 10" in backend,
"max size 10000":"maxSize = 10000" in backend,
"collection check":"collectionCheck = true" in backend,
"typed release handle":"owner.ReleaseTyped(bulletType, bullet)" in backend,
"type guard":"bullet.BulletType != bulletType" in backend,
"double release guard":"Double release or wrong typed-pool handle" in backend,
"velocity reset":"body.velocity = Vector2.zero" in backend,
"angular reset":"body.angularVelocity = 0f" in backend,
"bounded stack":"stack.Count >= maxSize" in backend,
"host BulletType property":"public int BulletType { get { return bulletType; } }" in host,
"host setter":"public void SetBulletType(int type)" in host,
"factory acquire":"backend.TryAcquire(request.BulletType" in factory,
"failed initialization has dedicated return path":"public bool ReleaseAfterFailedInitialization(IPVZBulletEntityPool typedPool)" in host,
"failed init returns through supplied typed pool":"typedPool.Release(this);" in host,
"factory handles initialization rejection separately":"acquired.ReleaseAfterFailedInitialization(typedPool);" in factory,
"launch rejection uses normal death path":"acquired.Die();" in factory,
"separate initialization and launch branches":"rejected its initialization configuration" in factory and "rejected its launch configuration" in factory,
"instantiate beneath inactive staging parent":"Instantiate(prefab, inactiveStagingRoot, false)" in backend,
"staging parent is inactive":"staging.SetActive(false)" in backend,
"activation deferred until after factory config":"acquired.ActivateForSpawn()" in factory,
"backend does not activate acquired instance":"bullet.gameObject.SetActive(true)" not in backend,
"runtime host exposes final activation":"public bool ActivateForSpawn()" in host,
"factory activates after initialize":"factory.index("acquired.Initialize(") < factory.index("acquired.ActivateForSpawn()"),
"factory activates after launch":"factory.index("acquired.Launch(") < factory.index("acquired.ActivateForSpawn()"),
"factory activates after acceleration":"factory.index("acquired.SetAcceleration(") < factory.index("acquired.ActivateForSpawn()"),
"pool deactivates on release":"bullet.gameObject.SetActive(false)" in backend,
"staging object created before initialized pool maps":"GameObject staging = new GameObject("BulletEntityInactiveStaging")" in backend}
failed=[k for k,v in checks.items() if not v]
if failed: raise SystemExit("FAIL: "+", ".join(failed))
print("PASS: typed BulletEntity pool static contract (%d checks)"%len(checks))
