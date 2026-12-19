from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gliner2 import GLiNER2

import json
import logging
import os
from contextlib import redirect_stdout
from pathlib import Path

from huggingface_hub import snapshot_download

from waveredact.utils.path_utils import get_app_data_dir

from .factory import Factory

logger = logging.getLogger(__name__)

class GlinerFactory(Factory):
    """
    Factory class responsible for downloading and instantiating the GLiNER2 model.

    Attributes:
        model_id        - HuggingFace model ID for GLiNER
        target_labels   - List of default entity labels to extract
    """
    def __init__(
        self,
        target_labels: list[str],
        model_id: str = "fastino/gliner2-privacy-filter-PII-multi",
    ):
        self.model_id = model_id

        safe_cache_dir = get_app_data_dir() / "files" / "gliner_models" / "gliner2"
        self._cache_dir = str(safe_cache_dir)

        self.target_labels = target_labels

    @property
    def cache_dir(self) -> str:
        """
            Cached dir read-only
        """
        return self._cache_dir

    def build(self) -> GLiNER2:
        """
        Download (if necessary), configure, and instantiate the GLiNER2 model.

        Return:
            GLiNER2 object ready for inference
        """
        cache_path = Path(self.cache_dir)

        if not (cache_path.exists() and any(cache_path.iterdir())):
            print(f"\n🌐 Model not found locally. Downloading '{self.model_id}'... (Could take some minutes)")
            cache_path.mkdir(parents=True, exist_ok=True)
            
            snapshot_download(repo_id=self.model_id, local_dir=self.cache_dir)
            print(f"\n✅ Model downloaded successfully and saved in '{self.cache_dir}'!")
        else:
            logger.info(f"\n📦 Found model '{self.cache_dir}'. Offline loading...")

        tok_config_path = cache_path / "tokenizer_config.json"
        if tok_config_path.exists():
            try:
                with open(tok_config_path, "r", encoding="utf-8") as f:
                    config = json.load(f)

                if "extra_special_tokens" in config and isinstance(config["extra_special_tokens"], list):
                    del config["extra_special_tokens"]

                    with open(tok_config_path, "w", encoding="utf-8") as fw:
                        json.dump(config, fw, indent=2)
            except Exception as e:
                raise Exception(f"Impossible to correct the tokenizer config: {e}")

        from gliner2 import GLiNER2

        with open(os.devnull, 'w', encoding="utf-8") as devnull, redirect_stdout(devnull):
            model = GLiNER2.from_pretrained(self.cache_dir, local_files_only=True)

        return model