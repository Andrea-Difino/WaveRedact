from typing import ClassVar

from waveredact.config.level import LevelSetter
from waveredact.core.memory_manager import MemoryManager
from waveredact.models.gguf import GGUFModel
from waveredact.utils.console import console

from .factory import Factory


class LLMFactory(Factory):

    MODELS_DICT: ClassVar = {
        "light" : ("gemma-3-4b-it-UD-Q5_K_XL.gguf", "unsloth/gemma-3-4b-it-GGUF"),
        "standard" : ("Qwen2.5-7B-Instruct-Q4_K_M.gguf", "bartowski/Qwen2.5-7B-Instruct-GGUF")
    }

    def __init__(self, memory_manager: MemoryManager, level_setter: LevelSetter):
        self.memory_manager = memory_manager
        self.level_setter = level_setter

        self.model_name: str = self.MODELS_DICT["standard"][1]

    def build(self) -> GGUFModel:
        available_ram = self.memory_manager.get_available_ram()

        if available_ram <= 8:
            console.print(f"[yellow]⚠️  Detected {available_ram:.1f}GB of available RAM (<= 8GB)[/yellow]")
            console.print("[info]📉 Loading smaller model (Gemma-3-4b) for better performance and stability.[/info]")
            self.model_name = self.MODELS_DICT["light"][0]
            return GGUFModel(self.MODELS_DICT["light"][0], self.MODELS_DICT["light"][1], self.level_setter.target_labels)

        console.print(f"[green]✅ Detected {available_ram:.1f}GB of available RAM (> 8GB)[/green]")
        console.print("[info]🚀 Loading the optimal model (Qwen2.5-7B) for best quality.[/info]")

        return GGUFModel(self.MODELS_DICT["standard"][0], self.MODELS_DICT["standard"][1], self.level_setter.target_labels)