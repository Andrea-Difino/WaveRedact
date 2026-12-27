from abc import ABC, abstractmethod


class Model(ABC):
    """
    Abstract base class for all language models used for extraction.
    """

    @abstractmethod
    def run_model(self, chunk: dict[int,str], ambiguous_idx: list[int] | None) -> dict[int, str]:
        """
        Execute the model on a given text chunk to identify sensitive indices.

        Params:
            chunk  (dict[int,str]) : Dictionary mapping indices to words
            ambiguous_idx (list[int] | None) : List of indices that the primary extractor was unsure about

        Returns:
            Dictionary mapping sensitive indices to their entity type labels
        """
        ...