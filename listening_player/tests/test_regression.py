"""Round-trip checks for mixed-language transcripts, without requiring the ASR environment."""
from pathlib import Path
import tempfile
import unittest

from listening_player.scripts import export_srt, text_align


class SubtitleRoundTrip(unittest.TestCase):
    def parse(self, lines, source, target, ext):
        body = export_srt.segments_to_srt([
            {"start": 2 * i, "end": 2 * i + 1, "en": first, "zh": second}
            for i, (first, second) in enumerate(lines)
        ])
        if ext == "vtt":
            body = "WEBVTT\n\n" + body.replace(",", ".")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ("sample." + ext)
            path.write_text(body, encoding="utf-8")
            rows = text_align.parse_file(path, source, target)
        return [(row["en"], row["zh"]) for row in rows]

    def test_ambiguous_latin_pair_follows_established_layout(self):
        rows = [("Guten Morgen.", "Buenos días."),
                ("Es gibt einen Zug um zehn Uhr.", "Hay un tren a las diez."),
                ("Danke!", "¡Gracias!")]
        for ext in ("srt", "vtt"):
            with self.subTest(ext=ext):
                self.assertEqual(self.parse(rows, "de", "es", ext), rows)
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


if __name__ == "__main__":
    unittest.main()
