from pathlib import Path
from unittest.mock import MagicMock

import pytest

from waveredact.services.transcribe import (
    FileData,
    TranscribeService,
    WordInterval,
)


class MockWord:
    """Emulate word object of faster_whisper."""

    def __init__(self, word: str, start: float, end: float):
        self.word = word
        self.start = start
        self.end = end


class MockSegment:
    """Emulate segment object of faster_whisper."""

    def __init__(self, words: list[MockWord] | None = None):
        self.words = words


class TestFileDataAndWordInterval:
    def test_word_interval_bounds(self):
        interval = WordInterval(word="hello", start=0.5, end=1.2)
        assert interval.bounds == (0.5, 1.2)

    def test_to_word_and_interval_maps(self):
        file_data = FileData(
            file_path=Path("sample.wav"),
            full_text="Hello world",
            indices_word_interval={
                0: WordInterval(word="Hello", start=0.0, end=0.5),
                1: WordInterval(word=" world", start=0.5, end=1.0),
            },
        )

        iw_pair, ival_pair = file_data.to_word_and_interval_maps()

        assert iw_pair == {0: "Hello", 1: " world"}
        assert ival_pair == {0: (0.0, 0.5), 1: (0.5, 1.0)}


class TestTranscribeService:
    def test_transcribe_audio_success(self):
        """Test the main transcription flow returning a populated FileData."""
        mock_model = MagicMock()

        word1 = MockWord(" Hello", 0.0, 1.5)
        word2 = MockWord(" world", 1.5, 2.5)
        segment1 = MockSegment([word1, word2])

        word3 = MockWord(" test", 3.0, 4.0)
        segment2 = MockSegment([word3])

        mock_model.transcribe.return_value = ([segment1, segment2], MagicMock())

        service = TranscribeService(mock_model)
        audio_path = Path("fake_audio.wav")
        result = service.transcribe_audio(audio_path)

        mock_model.transcribe.assert_called_once_with(
            "fake_audio.wav",
            beam_size=5,
            word_timestamps=True,
        )

        assert isinstance(result, FileData)
        assert result.file_path == audio_path
        # .strip() removes the leading space from " Hello"
        assert result.full_text == "Hello world test"
        assert result.indices_word_interval == {
            0: WordInterval(" Hello", 0.0, 1.5),
            1: WordInterval(" world", 1.5, 2.5),
            2: WordInterval(" test", 3.0, 4.0),
        }

        iw_pair, ival_pair = result.to_word_and_interval_maps()
        assert iw_pair == {0: " Hello", 1: " world", 2: " test"}
        assert ival_pair == {0: (0.0, 1.5), 1: (1.5, 2.5), 2: (3.0, 4.0)}

    def test_transcribe_audio_empty_segments(self):
        """Test behavior for silent/empty audio."""
        mock_model = MagicMock()
        mock_model.transcribe.return_value = ([], MagicMock())

        service = TranscribeService(mock_model)
        audio_path = Path("empty_audio.wav")
        result = service.transcribe_audio(audio_path)

        assert result.file_path == audio_path
        assert result.full_text == ""
        assert result.indices_word_interval == {}
        assert result.to_word_and_interval_maps() == ({}, {})

    @pytest.mark.parametrize("words_value", [[], None])
    def test_transcribe_audio_segment_without_words(self, words_value):
        """Test behavior when segments have empty list or None for words."""
        mock_model = MagicMock()
        segment_no_words = MockSegment(words=words_value)
        mock_model.transcribe.return_value = ([segment_no_words], MagicMock())

        service = TranscribeService(mock_model)
        audio_path = Path("weird_audio.wav")
        result = service.transcribe_audio(audio_path)

        assert result.full_text == ""
        assert result.indices_word_interval == {}

    def test_transcribe_batch_lazy_evaluation(self):
        """Test that transcribe_batch returns a lazy iterator over multiple files."""
        mock_model = MagicMock()
        mock_model.transcribe.side_effect = [
            ([MockSegment([MockWord("First", 0.0, 1.0)])], MagicMock()),
            ([MockSegment([MockWord("Second", 0.0, 1.2)])], MagicMock()),
        ]

        service = TranscribeService(mock_model)
        paths = [Path("a.wav"), Path("b.wav")]

        batch_iter = service.transcribe_batch(paths)
        # Verify laziness: transcribe has not been called before iterating
        mock_model.transcribe.assert_not_called()

        results = list(batch_iter)
        assert len(results) == 2
        assert mock_model.transcribe.call_count == 2
        assert results[0].file_path == Path("a.wav")
        assert results[0].full_text == "First"
        assert results[1].file_path == Path("b.wav")
        assert results[1].full_text == "Second"