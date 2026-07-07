from app.utils.scaling import ScreenMeta, map_model_to_screen

def test_map():
    meta = ScreenMeta(1920, 1080, 960, 540)
    assert map_model_to_screen(480, 270, meta) == (960, 540)
