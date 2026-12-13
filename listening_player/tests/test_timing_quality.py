"""Small speech-independent regressions for timed imports and long scripts."""
import unittest

from listening_player.scripts import text_align as align


class LanguageHints(unittest.TestCase):
    def test_timed_source_only(self):
        samples = {
            "en": ["The train comes at noon.", "Please bring your ticket.",
                   "We will meet at the station tomorrow morning."],
            "zh": ["请记得带上你的车票。"],
            "ja": ["明日は駅で会いましょう。"],
            "ko": ["내일 아침에 기차역에서 만나요."],
            "fr": ["Bonjour, comment allez-vous aujourd’hui ?"],
            "de": ["Guten Morgen.", "Bitte bringen Sie Ihre Fahrkarte mit."],
            "es": ["Hola, ¿cómo estás?", "Buenos días."],
            "ru": ["Поезд приходит в полдень."],
        }
        for expected, lines in samples.items():
            with self.subTest(lang=expected):
                rows = [dict(en=line, zh="干扰项不参与检测") for line in lines]
                self.assertEqual(align.timed_language(rows), expected)

    def test_abstain_for_ambiguous_samples(self):
        for raw in ["", "9:45, 2026", "Hello!", "東京大学", "ABC Inc.",
                    "Привіт. Як справи?", "Hello thank you. Bonjour merci salut."]:
            with self.subTest(raw=raw):
                self.assertEqual(align.timed_language([dict(en=raw)]), "")


class TimingQuality(unittest.TestCase):
    def test_token_timings_survive_spacing_and_unicode(self):
        pieces = [("  Ｃａｆｅ", .4), ("\u0301", .65), ("   noir!", 3.5)]
        result = align.token_anchors("Café noir.", 0, 4, pieces)
        self.assertEqual(result[0], ("café", 0, .65))
        self.assertEqual(result[1], ("noir", .65, 3.5))

    def test_corrupt_token_times_use_monotone_fallback(self):
        pairs = align.token_anchors("a b c", 0, 5, [("x", 4), ("y", .1)])
        self.assertEqual(pairs, [("a", 0, 1), ("b", 2, 3), ("c", 4, 5)])
        self.assertEqual(align.token_anchors(" ", 0, 1, [(" ", .2)]), [])

    def test_coverage_counts_only_usable_monotone_anchors(self):
        rows = [dict(en="One two."), dict(en="Three four.")]
        anchors = [("one", 1, 2), ("two", 2, 3), ("two", 1, 2),
                   ("three", float("nan"), 3.5), ("four", 4, 5)]
        stats = {}
        self.assertIs(align.align_script(rows, anchors, 6, stats=stats), rows)
        self.assertEqual(stats["alignment_match_ratio"], .75)
        self.assertEqual(rows[0]["start"], 1)
        self.assertLessEqual(rows[0]["end"], rows[1]["start"])
        self.assertEqual(rows[-1]["end"], 5)

    def test_repeated_script_with_intro_gaps_and_asr_errors(self):
        # >2000 tokens: almost every individual token used to be ignored.
        for lines in [
            ["我们明天上午一起去车站见面。", "记得带上你的车票。", "小李在车站等你。"],
            ["We will meet at the station tomorrow morning.",
             "Please remember to bring your ticket to the station.",
             "The train comes at noon and leaves in ten minutes."],
        ]:
            rows, expected = [], []
            anchors = [("intro", 0, 1.5)]
            time = 1.6
            for i in range(280):
                text = lines[i % len(lines)]
                rows.append(dict(en=text))
                expected.append(time)
                for k, token in enumerate(align.TOKEN.findall(align.normalize(text))):
                    if i % 17 == 11 and k == 2:
                        continue
                    if i % 13 == 10 and k == 3:
                        token = "wrong"
                    anchors.append((token, time, time + .11))
                    time += .13
                time += 3.1 if i % 8 == 4 else .16
            stats = {}
            original = [r["en"] for r in rows]
            align.align_script(rows, anchors, time, stats)
            self.assertEqual(original, [r["en"] for r in rows])
            self.assertGreater(stats["alignment_match_ratio"], .95)
            self.assertLess(max(abs(row["start"] - t) for row, t in zip(rows, expected)), .1)
            self.assertTrue(all(a["end"] <= b["start"] for a, b in zip(rows, rows[1:])))

    def test_no_match_does_not_invent_coverage(self):
        stats = {}
        rows = [dict(en="Hello."), dict(en="Goodbye.")]
        align.align_script(rows, [("unrelated", 0, 5)], 10, stats)
        self.assertEqual(stats["alignment_match_ratio"], 0)
        self.assertTrue(0 <= rows[0]["start"] < rows[0]["end"] <= rows[1]["start"] < rows[1]["end"] <= 10)
        self.assertEqual(align.align_script([], [], 0), [])


if __name__ == "__main__":
    unittest.main()
