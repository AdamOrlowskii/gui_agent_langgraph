from PIL import Image
from app.perception.screenshot import _resize_preserving_aspect

def test_resize():
    img = Image.new("RGB", (3000, 1500), "white")
    out = _resize_preserving_aspect(img, 1000)
    assert out.size == (1000, 500)
