from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from faster_whisper import WhisperModel

class WordInterval(NamedTuple):
    word: str
    start: float
    end: float

    @property
    def bounds(self) -> tuple[float, float]:
        """Return the interval as a tuple (start, end)."""
        return (self.start, self.end)

@dataclass(slots=True, frozen=True)
class FileData:
    file_path: Path
    full_text: str
    indices_word_interval: dict[int, WordInterval]

    def to_word_and_interval_maps(
        self,
    ) -> tuple[dict[int, str], dict[int, tuple[float, float]]]:
        index_word: dict[int, str] = {}
        index_interval: dict[int, tuple[float, float]] = {}

        for idx, item in self.indices_word_interval.items():
            index_word[idx] = item.word
            index_interval[idx] = item.bounds

        return index_word, index_interval

class TranscribeService:
    """
    Handle transcription of audio files using WhisperModel.

    Attributes:
        model (WhisperModel): WhisperModel instance
    """

    def __init__(self, model: WhisperModel):
        self.model = model

    def transcribe_audio(self, audio_path: Path) -> FileData:
        """
        Transcribe the given audio file and populate full text, word pairs, and interval pairs.

        Params:
            audio_path (Path): Path to the audio file

        Returns:
            FileData (NamedTuple): Tuple mapping indices to words and intervals
        """

        segments, _ = self.model.transcribe(
            str(audio_path), 
            beam_size=5, 
            word_timestamps=True
        )

        all_words = (
            word
            for segment in segments
            if segment.words
            for word in segment.words
        )

        indexed_words: dict[int, WordInterval] = {}
        text_chunks: list[str] = []

        for idx, word in enumerate(all_words):
            text_chunks.append(word.word)
            indexed_words[idx] = WordInterval(
                word=word.word,
                start=word.start,
                end=word.end,
            )

        return FileData(
            file_path=audio_path,
            full_text="".join(text_chunks).strip(),
            indices_word_interval=indexed_words,
        )

    def transcribe_batch(self, audio_paths: Iterable[Path]) -> Iterator[FileData]:
        """
        Lazily transcribe multiple audio files one by one.

        Params:
            audio_paths (Iterable[Path]) : iterable with all the audio paths involved

        Returns:
            iterator (Iterator[FileData]): iterator over the files data
        """
        for path in audio_paths:
            yield self.transcribe_audio(path)
        
    
