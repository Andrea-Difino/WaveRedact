

class Chunker:
    """
    Split the text into chunks using an overlap to prevent cutting off words at boundaries.

    Attributes:
        overlap (int) : Number of tokens to overlap between chunks. Default value is 20
        batch_size (int) : Maximum number of tokens per chunk. Default values is 100
    """

    def __init__(self, overlap: int = 20, batch_size: int = 100):
        if batch_size <= 0:
            raise ValueError("batch_size must be greater than 0")
        if overlap < 0 or overlap >= batch_size:
            raise ValueError("overlap must be non-negative and lower than batch_size")
        
        self.overlap = overlap
        self.batch_size = batch_size

    def chunk_text(self, full_text: dict[int,str]) -> list[dict[int,str]]:
        """
        Divide the full text dictionary into smaller chunks.

        Params:
            full_text (dict[int, str]) : Dictionary mapping indices to words

        Returns:
            List of chunk dictionaries mapping indices to words
        """
        step = self.batch_size - self.overlap
        items = list(full_text.items())
        if not items:
            return []
        
        chunks = []
        for i in range(0, len(items), step):
            if i + self.batch_size >= len(items):
                chunks.append(dict(items[i:]))
                break
            
            chunks.append(dict(items[i : i + self.batch_size]))

        return chunks