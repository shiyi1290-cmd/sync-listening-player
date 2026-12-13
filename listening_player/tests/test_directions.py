"""Playback safety for imported subtitles, including tracks from version 1.0.0."""
import unittest

from listening_player.scripts.directions import protect_narration


class DirectionBoundaries(unittest.TestCase):
    def check_kinds(self, texts, expected):
        rows = [
            {"kind": "question" if text.startswith("Question ") else "direction",
             "en": text, "id": i, "start": i, "end": i + 0.9}
            for i, text in enumerate(texts)
        ]
        original = [dict(row) for row in rows]
        protect_narration(rows)
        self.assertEqual(rows, [dict(row, kind=kind) for row, kind in zip(original, expected)])
        # Loading the same track twice must not change any further cues.
        again = [dict(row) for row in rows]
        protect_narration(again)
        self.assertEqual(again, rows)

    def test_ungrouped_story(self):
        self.check_kinds(["Directions: Listen to the story.", "The train leaves at noon.",
                          "Question 3. Where is it going?"], ["direction", "passage", "question"])

    def test_multiple_instructions(self):
        self.check_kinds(["Section A.", "Choose the best answer.", "A driver asked for directions."],
                         ["direction", "direction", "passage"])

    def test_group_heading_does_not_cross_sections(self):
        self.check_kinds(["Section A.", "Our train is late.", "Section B.", "Write down a letter.",
                          "Conversation One."], ["direction", "passage", "direction", "direction", "direction"])

    def test_not_all_future_tense_is_an_instruction(self):
        self.check_kinds(["You will hear two conversations.", "You will hear church bells."],
                         ["direction", "passage"])

    def test_mixed_cue_is_kept_intact(self):
        self.check_kinds(["Directions: Listen carefully. The train is late.", "Question 1. Why?"],
                         ["passage", "question"])


if __name__ == "__main__":
    unittest.main()
