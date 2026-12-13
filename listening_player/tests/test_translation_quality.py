"""Behavioral checks for the offline translation gate, without loading model weights."""
import unittest

from listening_player.scripts.translation_quality import (
    clean_translation, translate_once, translation_script_ok,
)


class TranslationTests(unittest.TestCase):
    def test_echoes_including_short_and_same_script(self):
        for src, dest, lang in [
            ('I agree.', 'I agree!', 'zh'), ('No way.', 'No way.', 'de'),
            ('Got it.', 'Got it', 'zh'), ('Hello!', 'Hello!', 'zh'),
            ('The station is next.', 'The station is next.', 'fr'),
            ('我已经准备好了。', '我已经准备好了。', 'ja'),
            ('Where is the hotel?', 'Where is the hotel? 酒店', 'zh'),
        ]:
            with self.subTest(src=src):
                self.assertFalse(translation_script_ok(src, dest, lang))

    def test_names_numbers_and_valid_repetition_survive(self):
        for src, dest, lang in [
            ('Microsoft Excel', 'Microsoft Excel', 'zh'), ('BBC', 'BBC', 'de'),
            ('2026', '2026', 'ko'), ('No, no, wait!', '不，不，等一下！', 'zh'),
            ('See you there.', 'Wir sehen uns dort.', 'de'), ('Hello.', '你好。', 'zh'),
        ]:
            with self.subTest(src=src):
                self.assertTrue(translation_script_ok(src, dest, lang))

    def test_runaway_generation(self):
        self.assertFalse(translation_script_ok('Are you there?', '你在吗？' * 13, 'zh'))
        self.assertEqual(clean_translation('译文： “已经到了。”'), '已经到了。')

    def test_distinct_lines_only_preserving_manual_and_cue_order(self):
        cues = [
            dict(en='The longer sentence.', zh='', start=2),
            dict(en='Thanks.', zh='已有译文', start=4),
            dict(en='Go.', zh=' ', start=6),
            dict(en='The longer sentence.', zh='', start=8),
        ]
        calls = []
        def model(rows, **_):
            calls.append([s['en'] for s in rows])
            for row in rows:
                row['zh'] = {'Go.':'走。', 'The longer sentence.':'较长的句子。'}[row['en']]

        translate_once(cues, model, target_lang='zh')
        self.assertEqual(calls, [['Go.', 'The longer sentence.']])
        self.assertEqual([r['start'] for r in cues], [2, 4, 6, 8])
        self.assertEqual([r['zh'] for r in cues], ['较长的句子。', '已有译文', '走。', '较长的句子。'])
