from app.perception.models import StructuralPerception, UIElement
from app.perception.merge import merge_structural

def test_merge():
    a = StructuralPerception(elements=[UIElement(id=1,type="ocr_text",text="OK",bbox=(1,1,10,10),confidence=0.7,source="ocr")], source=["ocr"], confidence=0.7)
    b = StructuralPerception(elements=[UIElement(id=2,type="Button",text="OK",bbox=(20,20,50,40),confidence=0.9,source="ui_tree")], source=["ui_tree"], confidence=0.9)
    out = merge_structural(a,b)
    assert len(out.elements) == 2
    assert out.confidence == 0.9
