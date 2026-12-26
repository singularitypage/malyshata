from malyshata.card_art import prepare_photo_cover
from malyshata.moments import MOMENTS, ROMANTIC_QUOTES


def test_six_moments_map_exactly_to_six_photos():
    expected = [
        'Ты самое лучшее, что я когда-либо в этой жизни встречал',
        'Я помню, чего ты больше всего хотела',
        'На тебе любая одежда выглядит прекрасно',
        'Твой взгляд завораживает',
        'Нарисованная, но настоящая',
        'моя любимая дружная семья',
    ]
    assert [m.caption for m in MOMENTS] == expected
    assert list(ROMANTIC_QUOTES) == expected
    assert [m.photo for m in MOMENTS] == [f'moment_{i:02d}.jpg' for i in range(1, 7)]
    for moment in MOMENTS:
        assert moment.photo_path.is_file(), moment.photo_path
        assert moment.photo_path.stat().st_size > 50_000
        cover = prepare_photo_cover(str(moment.photo_path), width=372, height=350, dpr=2.0)
        assert cover is not None and not cover.isNull()
        assert (cover.width(), cover.height()) == (744, 700)
