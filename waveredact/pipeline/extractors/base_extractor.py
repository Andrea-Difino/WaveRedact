from abc import ABC, abstractmethod
from typing import NamedTuple


class ExtractionResult(NamedTuple):
    start: int
    end: int
    confidence_score: float
    entity_label: str

class BaseExtractor(ABC):
    """
    Abstract base class for all sensitive data extractors.
    """
    @abstractmethod
    def extract(self, text: str) -> list[ExtractionResult]:
        """
        Extract coordinates corresponding to the position of sensitive data

        Params:
            text (str) : text of the current chunk
    
        Returns:
            list of coordinates, confidence score, and entity type label: [(start, end, score, label)]
        """
        ...