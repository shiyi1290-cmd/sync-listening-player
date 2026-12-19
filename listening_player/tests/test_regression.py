"""Round-trip checks for mixed-language transcripts, without requiring the ASR environment."""
from pathlib import Path
import tempfile
import unittest

from listening_player.scripts import export_srt, text_align


class SubtitleRoundTrip(unittest.TestCase):
    def parse(self, lines, source, target, ext, *, bilingual=True):
        body = export_srt.segments_to_srt([
            {"start": 2 * i, "end": 2 * i + 1, "en": first, "zh": second}
            for i, (first, second) in enumerate(lines)
        ])
        if ext == "vtt":
            body = "WEBVTT\n\n" + body.replace(",", ".")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ("sample." + ext)
            path.write_text(body, encoding="utf-8")
            rows = text_align.parse_file(path, source, target, bilingual=bilingual)
        return [(row["en"], row["zh"]) for row in rows]

    def test_ambiguous_latin_pair_follows_established_layout(self):
        rows = [("Guten Morgen.", "Buenos días."),
                ("Es gibt einen Zug um zehn Uhr.", "Hay un tren a las diez."),
                ("Danke!", "¡Gracias!")]
        for ext in ("srt", "vtt"):
            with self.subTest(ext=ext):
                self.assertEqual(self.parse(rows, "de", "es", ext), rows)
                self.assertEqual(self.parse(rows, "de", "zh", ext), rows)
                reversed_rows = [(b, a) for a, b in rows]
                self.assertEqual(self.parse(reversed_rows, "de", "es", ext), rows)

    def test_mixed_announcement_is_not_concatenated(self):
        rows = [("试音结束", "试音结束。"), ("Hello!", "你好！"), ("Thanks.", "谢谢。")]
        self.assertEqual(self.parse(rows, "auto", "zh", "srt"), rows)

    def test_wrapped_monolingual_text_is_not_split(self):
        wrapped = [("First half of", "a sentence."), ("Second half", "of another sentence.")]
        self.assertEqual(self.parse(wrapped, "en", "zh", "srt"),
                         [("First half of a sentence.", ""), ("Second half of another sentence.", "")])

    def test_two_line_format_is_not_applied_to_single_line_cue(self):
        rows = [("Good morning.", "早上好。"), ("Hello.", "你好。"), ("By the way.", "")]
        self.assertEqual(self.parse(rows, "en", "zh", "vtt"), rows)

    def test_partial_bilingual_cues_keep_their_own_order(self):
        for ext in ("srt", "vtt"):
            for source in ("auto", "en"):
                for reverse in (False, True):
                    with self.subTest(ext=ext, source=source, reverse=reverse):
                        pair = ("The train leaves at nine.", "列车九点出发。")
                        rows = [("Hello.", ""), pair[::-1] if reverse else pair]
                        expected = [rows[0], pair]
                        self.assertEqual(self.parse(rows, source, "zh", ext), expected)
                        rows.append(("Please use platform four.", ""))
                        self.assertEqual(self.parse(rows, source, "zh", ext), expected + rows[2:])

    def test_sparse_pair_does_not_split_wrapped_text_or_names(self):
        rows = [("The train leaves\nat nine.", "列车九点\n出发。"),
                ("We are going to", "Los Angeles."), ("James", "Brown")]
        expected = [("The train leaves at nine.", "列车九点出发。"),
                    ("We are going to Los Angeles.", ""), ("James Brown", "")]
        for ext in ("srt", "vtt"):
            self.assertEqual(self.parse(rows, "en", "zh", ext), expected)

    def test_bilingual_majority_does_not_split_english_line_wraps(self):
        pairs = [("Good morning.", "早上好。"), ("Hello.", "你好。"), ("Thanks!", "谢谢！")]
        wrapped = [("The train goes to", "Los Angeles."), ("James", "Brown")]
        for source in ("auto", "en"):
            self.assertEqual(self.parse(pairs + wrapped, source, "zh", "srt"),
                             pairs + [("The train goes to Los Angeles.", ""), ("James Brown", "")])
            self.assertEqual(self.parse(pairs[:2] + [pairs[2][::-1]], source, "zh", "srt"), pairs)
        self.assertEqual(self.parse(pairs + [("这是", "同一句话。")], "auto", "zh", "vtt"),
                         pairs + [("这是同一句话。", "")])

    def test_sparse_latin_pair_needs_more_than_a_place_name(self):
        pair = ("Please take the train to the city at nine.",
                "Por favor tome el tren a la ciudad a las nueve.")
        rows = [pair, ("We are going to", "Los Angeles."), ("Next stop.", ""), ("Bye!", "")]
        self.assertEqual(self.parse(rows, "en", "es", "vtt"),
                         [pair, ("We are going to Los Angeles.", ""), *rows[2:]])

    def test_reversed_english_translation_is_stable_when_a_line_is_missing(self):
        pairs = [("The train leaves at nine.", "列车九点出发。"),
                 ("Please go to platform four.", "请前往四号站台。")]
        self.assertEqual(self.parse(pairs, "auto", "en", "srt"), [(b, a) for a, b in pairs])
        self.assertEqual(self.parse([pairs[0], (pairs[1][1], "")], "auto", "en", "srt"),
                         [pairs[0][::-1], (pairs[1][1], "")])
        self.assertEqual(self.parse(pairs, "auto", "fr", "vtt"), pairs)
        sparse = [pairs[0], (pairs[1][0], "")]
        self.assertEqual(self.parse(sparse, "en", "fr", "vtt"), sparse)

    def test_separate_translation_file_disables_bilingual_splitting(self):
        rows = [("Hello.", "你好。"), ("Goodbye.", "")]
        self.assertEqual(self.parse(rows, "en", "zh", "srt", bilingual=False),
                         [("Hello. 你好。", ""), ("Goodbye.", "")])


if __name__ == "__main__":
    unittest.main()
