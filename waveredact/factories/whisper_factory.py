import logging

from faster_whisper import WhisperModel

from waveredact.core.gpu_setup import GPUEnvironmentManager

from .factory import Factory

logger = logging.getLogger(__name__)
FORMAT = "%(asctime)s %(message)s"
logging.basicConfig(datefmt=FORMAT, level=logging.WARNING, force=True)


class WhisperFactory(Factory):
    """
    Factory class responsible for instantiating the WhisperModel.

    Attributes:
        model_name (GPUEnvironmentManager) : Name of the Whisper model to load
        gpu_manager  (str)   : GPUEnvironmentManager instance to configure hardware acceleration. Default value is "large-v3-turbo"
    """
    def __init__(
        self,
        gpu_manager: GPUEnvironmentManager,
        model_name: str = "large-v3-turbo",
    ):
        self.model_name = model_name
        self.gpu_manager = gpu_manager

    def build(self) -> WhisperModel:
        """
        Build and return a configured WhisperModel instance.

        Returns:
            WhisperModel object ready for inference
        """
        device = self.gpu_manager.get_device()
        return WhisperModel(
            self.model_name,
            device=device,
            compute_type=self.gpu_manager.get_compute_type(device),
        )
