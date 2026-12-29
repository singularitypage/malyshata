from malyshata.card_art import _caption_layout, prepare_photo_cover
from malyshata.moments import (MOMENTS, ROMANTIC_QUOTES, moment_for_quote,
                               moment_index_for_quote)

ORIGINAL = [
    'Ты самое лучшее, что я когда-либо в этой жизни встречал',
    'Я помню, чего ты больше всего хотела',
    'На тебе любая одежда выглядит прекрасно',
    'Твой взгляд завораживает',
    'Нарисованная, но настоящая',
    'моя любимая дружная семья',
]


def test_original_six_moments_keep_their_photos_and_main_captions():
    assert [m.photo for m in MOMENTS[:6]] == [f'moment_{i:02d}.jpg' for i in range(1, 7)]
    assert [m.caption for m in MOMENTS[:6]] == ORIGINAL
    assert all(len(m.captions) >= 3 for m in MOMENTS[:6]), 'у старых фото теперь несколько подписей'


def test_new_photos_have_requested_captions():
    expected = {
        'Это ты, когда ты устала :3': 'moment_07.jpg',
        'Приятные флешбеки учебы': 'moment_09.jpg',
        'Это ты, когда видишь вкусняшки :3': 'moment_10.jpg',
        'Маленький малышонок :3': 'moment_11.jpg',
    }
    mapping = {quote: moment.photo for moment in MOMENTS for quote in moment.captions}
    for quote, photo in expected.items():
        assert mapping.get(quote) == photo, (quote, mapping.get(quote))
    assert mapping['Самые тёплые воспоминания — с самыми родными'] == 'moment_08.jpg'
    assert len(MOMENTS) == 11


def test_quote_pool_has_more_captions_and_maps_every_quote_to_its_photo():
    assert len(ROMANTIC_QUOTES) > len(ORIGINAL)
    assert len(ROMANTIC_QUOTES) == len(set(ROMANTIC_QUOTES))
    for index, quote in enumerate(ROMANTIC_QUOTES):
        moment = moment_for_quote(index)
        assert quote in moment.captions
        assert MOMENTS[moment_index_for_quote(index)] == moment
    # Старый код по-прежнему может обращаться к первой подписи как к Moment.caption.
    assert all(moment.caption == moment.captions[0] for moment in MOMENTS)


def test_every_caption_fits_three_lines_on_the_card():
    for quote in ROMANTIC_QUOTES:
        font, lines, _line_height = _caption_layout(quote)
        assert len(lines) <= 3, (quote, lines)
        assert font.pixelSize() > 0


def test_every_moment_photo_loads_into_the_gallery_cover():
    for moment in MOMENTS:
        assert moment.photo_path.is_file(), moment.photo_path
        assert moment.photo_path.stat().st_size > 50_000, moment.photo_path
        cover = prepare_photo_cover(str(moment.photo_path), width=372, height=350, dpr=2.0)
        assert cover is not None and not cover.isNull()
        assert (cover.width(), cover.height()) == (744, 700)
