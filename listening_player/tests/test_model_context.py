"""Regression cases for automatic speech recognition and local subtitle translation."""
import unittest

from listening_player.scripts import text_align, translation_quality as tq


class TailEchoTests(unittest.TestCase):
    sentence = "Keep your train ticket with you throughout the journey."

    def test_impossibly_short_exact_repeat_at_the_end(self):
        cues = [dict(start=16.48, end=20.44, en=self.sentence),
                dict(start=20.44, end=20.90, en=self.sentence)]
        text_align.merge_asr_tail_echo(cues, 20.9)
        self.assertEqual(cues, [dict(start=16.48, end=20.9, en=self.sentence)])

    def test_keep_real_repetitions_and_unrelated_words(self):
        for first, last, start, end, duration in [
            ("Yes!", "Yes!", 3.9, 4.1, 4.1),
            (self.sentence, self.sentence, 4, 7.1, 7.1),
            (self.sentence, self.sentence, 4, 4.35, 30),
            (self.sentence, self.sentence, 4.6, 4.9, 4.9),
            (self.sentence, self.sentence.replace("your", "my"), 4, 4.3, 4.3),
        ]:
            with self.subTest(last=last, start=start, duration=duration):
                cues = [dict(start=0, end=min(4, start), en=first),
                        dict(start=start, end=end, en=last)]
                expected = [row.copy() for row in cues]
                text_align.merge_asr_tail_echo(cues, duration)
                self.assertEqual(cues, expected)


class LocalContextTests(unittest.TestCase):
    def test_context_precedes_filtering_and_batching(self):
        cues = [
            dict(en="The train leaves at nine.", zh="手写译文。"),
            dict(en="Please use platform four.", zh=""),
            dict(en="Choose a cloud service.", zh="选择云服务。"),
            dict(en="Please use platform four.", zh=""),
        ]
        seen = []

        def translator(batch, **kwargs):
            for row in batch:
                seen.append(row["previous"])
                row["zh"] = "请使用四号站台。" if "train" in row["previous"] else "请使用平台四。"

        tq.translate_once(cues, translator, use_context=True, source_lang="en", target_lang="zh")
        self.assertEqual(seen, [cues[0]["en"], cues[2]["en"]])
        self.assertEqual([row["zh"] for row in cues], ["手写译文。", "请使用四号站台。", "选择云服务。", "请使用平台四。"])
        self.assertTrue(all(set(row) == {"en", "zh"} for row in cues))

    def test_context_boundary_and_retry(self):
        sample = "Is this the right one?"
        previous = "The train is waiting."
        prompt = tq.local_messages(sample, "en", "zh", previous=previous)
        self.assertNotIn(previous, prompt[0]["content"])
        self.assertIn(previous, prompt[1]["content"])
        self.assertIn(sample, prompt[1]["content"])
        self.assertNotIn(previous, str(tq.local_messages(sample, "en", "zh", retry=True, previous=previous)))
        rows = [dict(en=previous, zh="火车在等。", group="A"), dict(en=sample, zh="", group="B")]

        def translator(batch, **kwargs):
            self.assertEqual(batch[0]["previous"], "")
            batch[0]["zh"] = "是这个吗？"

        tq.translate_once(rows, translator, use_context=True, source_lang="en", target_lang="zh")

    def test_long_sentence_uses_self_contained_prompt(self):
        rows = [dict(en="Welcome to the show.", zh="欢迎收看。"),
                dict(en="Today we are speaking with a landscape designer about the future of city parks.", zh="")]

        def translator(batch, **kwargs):
            self.assertEqual(batch[0]["previous"], "")
            batch[0]["zh"] = "今天我们将与一位景观设计师聊聊城市公园的未来。"

        tq.translate_once(rows, translator, use_context=True, source_lang="en", target_lang="zh")
