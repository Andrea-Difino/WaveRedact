

class ChunkMapper:
    """
    Map chunks of text back to their original indices in the transcribed word list.

    Attributes:
        chunk  (dict[int, str]) : Dictionary mapping original indices to words in the chunk
    """
    def __init__(self, chunk: dict[int, str]):
        self.chunk = chunk
        self._text = ""
        self._char_mapping = {}
        self._build_mapping()

    @property
    def text(self):
        return self._text

    @property
    def char_mapping(self):
        return self._char_mapping

    def _build_mapping(self) -> None:
        curr_char = 0
        for original_idx, word_text in self.chunk.items():
            start_char = curr_char
            self._text += word_text
            end_char = len(self.text)
            self.char_mapping[original_idx] = (start_char, end_char)
            curr_char = end_char

    def get_original_idxs(self, char_start: int, char_end: int) -> list[int]:
        """
        Convert char position in the true Whisper IDs
        
        Params:
            char_start (int) : position of the beginning char
            char_end (int)  : position of the ending char
        
        Returns:
            ids of the words in the Whisper transcription
        """
        found_idxs = []
        for idx, (w_start, w_end) in self.char_mapping.items():
            if char_start < w_end and char_end > w_start:
                found_idxs.append(idx)
        return found_idxs