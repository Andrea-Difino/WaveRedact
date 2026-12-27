from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gliner2 import GLiNER2

from .base_extractor import BaseExtractor, ExtractionResult


class GlinerExtractor(BaseExtractor):
    """
    Extract sensitive entities using the GLiNER2 model.

    Attributes:
        target_labels (list[str]) : List of entity labels to extract (e.g., PERSON, LOCATION)
        threshold  (float) : Confidence threshold for entity extraction
        model  (GLiNER2) : GLiNER2 model instance
    """
    def __init__(self, model: GLiNER2, target_labels: list[str], threshold: float):
        self.target_labels = target_labels
        self.threshold = threshold
        self.model = model

    def extract(self, text: str) -> list[ExtractionResult]:
        output = self.model.extract_entities(text, self.target_labels, threshold=self.threshold, include_spans=True, include_confidence=True)

        entities_dict = output.get("entities", {})

        extracted_tuples = set()

        for label, entities_list in entities_dict.items():
            for entity in entities_list:
                score = float(entity.get("confidence", 0.0))
                extracted_tuples.add(ExtractionResult(entity["start"], entity["end"], score, label))

        return sorted(extracted_tuples, key=lambda x: x[0])