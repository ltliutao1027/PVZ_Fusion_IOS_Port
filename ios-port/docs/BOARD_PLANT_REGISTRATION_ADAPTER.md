# Board plant registration adapter

PVZBoardPlantRegistry is a port-side data adapter for the recovered NewPVZ Board.RegisterPlant and Board.UnregisterPlant behavior. It is separate from PVZGridSpatialLayout and PVZGridPlacementResolver.

## Native behavior supported by disassembly

- Registration removes a plant from its previous Board when it belongs to another Board.
- The plant is added to the receiving Board's plants list.
- Its theColumn / theRow coordinates are used to look up Grid cells.
- Each existing Grid in the plant's column span receives the same plant reference; ordinary plants span one column and CobCannon (47) spans two.
- Unregistration removes the plant from the Board list and from the same one/two Grid cell lists.

## Adapter behavior

- PVZBoardPlantHandle is an identity token. The Unity-facing layer must maintain one token per live PlantEntity.
- RegisterPlant preserves identity and list membership; re-registering with the same Board is idempotent.
- MovePlant unregisters using old coordinates before updating and registering at new coordinates, preventing stale cell references.
- Registration preserves the Board-level list entry even if one or more target columns are outside the configured grid, while attaching only to cells that exist. This matches the recovered loop's per-column TryGetGrid pattern as far as currently established.
- A cell's Board association is recorded when registration touches it. Unregister removes plant membership but does not clear that association, matching the observed separation between Board assignment and plant-list removal.

## Not implemented / not claimed

- No Unity PlantEntity or Grid objects are created.
- No placement eligibility, fusion, health repair, terrain flags, events, or UI are executed here.
- Exact native behavior for duplicate registration, exceptions, destroyed entities, and concurrent mutation is not fully recovered.
- The adapter has not been compiled or run in Unity. Its EditMode tests are source additions pending Unity Test Runner execution.
