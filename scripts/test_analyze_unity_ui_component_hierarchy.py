import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("ui_hierarchy", Path(__file__).with_name("analyze_unity_ui_component_hierarchy.py"))
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)

class Type:
    def __init__(self, name): self.name = name
class Assets:
    name = "resources.assets"
class Obj:
    def __init__(self, path_id, kind, data):
        self.path_id, self.type, self.assets_file, self.data = path_id, Type(kind), Assets(), data
    def read(self): return self.data
class PPtr:
    def __init__(self, path_id, file_id=0): self.path_id, self.file_id = path_id, file_id

def run():
    assert M.ptr({"m_FileID": "0", "m_PathID": "12"}) == {"file_id": 0, "path_id": 12}
    assert M.classify_component([{"name": "m_Sprite"}, {"name": "m_FillMethod"}]) == "Image"
    objects = [
        Obj(100, "GameObject", {"m_Name": "HealthIcon", "m_IsActive": True, "m_Layer": 5,
            "m_Component": [{"component": PPtr(101)}, {"component": PPtr(102)}]}),
        Obj(101, "RectTransform", {"m_GameObject": PPtr(100), "m_Father": PPtr(0),
            "m_AnchoredPosition": {"x": 4, "y": 8}, "m_SizeDelta": {"x": 32, "y": 32}}),
        Obj(102, "CanvasRenderer", {}),
        Obj(200, "Sprite", {"m_Name": "HealthIconSprite", "m_Rect": {"width": 32, "height": 32}}),
    ]
    report = {"reader": "test", "objects": [{"assets_file": "resources.assets", "path_id": "300", "status": "read",
        "fields": [{"name": "m_GameObject", "children": [{"name": "m_FileID", "value": "0"}, {"name": "m_PathID", "value": "100"}]},
                   {"name": "m_Sprite", "children": [{"name": "m_FileID", "value": "0"}, {"name": "m_PathID", "value": "200"}]},
                   {"name": "m_FillMethod"}]}]}
    result = M.build_report(report, objects)
    assert result["resolved_owner_count"] == 1
    assert result["resolved_image_sprite_count"] == 1
    row = result["components"][0]
    assert row["owner_game_object"]["name"] == "HealthIcon"
    assert row["owner_game_object"]["hierarchy_chain"][0]["transform_path_id"] == "101"
    assert row["sprite"]["name"] == "HealthIconSprite"
    print("UI component hierarchy analyzer tests passed")

if __name__ == "__main__": run()
