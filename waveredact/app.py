from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from waveredact.core.gpu_setup import GPUEnvironmentManager
    from waveredact.models.gguf import GGUFModel
    from waveredact.pipeline.privacy_pipeline import DataPrivacyPipeline
    from waveredact.services.llama_server import LlamaServerService

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import tqdm

from waveredact.audio.audio_manager import IOAudioManager
from waveredact.config.level import LevelSetter
from waveredact.core.memory_manager import MemoryManager
from waveredact.pipeline.chunk import Chunker
from waveredact.pipeline.mapper import ChunkMapper
from waveredact.services.compliance import ComplianceManager, RedactResult
from waveredact.services.process_lock import InterProcessQueueLock
from waveredact.services.transcribe import FileData, TranscribeService
from waveredact.utils.console import console
from waveredact.utils.path_utils import get_app_data_dir

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class AppConfig:
    level: str
    auto: bool
    use_llm: bool
    mode: str
    file: str | None
    folder: str | None
    custom_labels: str | None
    server_port: int = 8080


class WaveRedactApplication:
    """
        Facade class with a main method run() to run the entire redaction pipeline.

        Attributes:
            config (AppConfig): dataclass used to get values set by the user in the terminal and the server default port
            approval_callback (Callable[[list[str]], bool]): callback used in the interactive mode to ask the user if the labels found are good or not
            SERVER_PORT (int): port used to host the llama server
    """
    def __init__(
        self,
        config: AppConfig,
        approval_callback: Callable[[list[str]], bool] | None = None,
    ):
        self.config = config
        self.approval_callback = approval_callback

        self._chunker = Chunker()
        self._memory_manager = MemoryManager()
        self._levels_setter = LevelSetter(
            not self.config.auto,
            level_name=self.config.level,
            custom_label_file=self.config.custom_labels,
        )

        self._progress_bar = None

        self.SERVER_PORT = config.server_port

    def run(self) -> None:

        if self.config.file:
            audio_manager = IOAudioManager(input_path=self.config.file, is_file=True)
        else:
            audio_manager = IOAudioManager(input_path=self.config.folder, is_file=False)  # type: ignore

        audios = audio_manager.get_audio()
        if not audios:
            console.print(
                "[warning]⚠️ There's no audio to process. Terminating process...[/warning]"
            )
            return

        lock_file = get_app_data_dir() / "waveredact_gpu.lock"

        with InterProcessQueueLock(
            lock_file, 
            on_wait = lambda: console.print(
                "[yellow]Another WaveRedact instance is currently using the GPU. Waiting in queue...[/yellow]\n"
            )
        ):  
            from waveredact.core.gpu_setup import GPUEnvironmentManager

            gpu_setup = GPUEnvironmentManager()
            gpu_setup.ensure_gpu_ready()

            server: LlamaServerService | None = None
            try:
                transcriptions = self._run_transcription_phase(gpu_setup, audios)
                llm_model, server = self._setup_optional_llm(gpu_setup)
                privacy_pipeline = self._build_privacy_pipeline(llm_model)

                compliance_manager = ComplianceManager()

                if self.config.auto:
                    self._progress_bar = tqdm.tqdm(
                        desc="Removing sensitive informations from audios",
                        total=len(audios),
                        leave=False,       
                    )
                
                results: list[RedactResult] = [
                    self._redact_single_audio(
                        file_data=file_data,
                        audio_manager=audio_manager,
                        privacy_pipeline=privacy_pipeline,
                        compliance_manager=compliance_manager,
                        use_llm=self.config.use_llm and llm_model is not None
                    ) 
                    for file_data in transcriptions
                ]

                if results:
                    first_censored_dir = Path(results[0].censored_path).parent
                    compliance_manager.save_report(results, str(first_censored_dir))
                    print(f"\n📄 Compliance report saved at {first_censored_dir}")

            except (FileNotFoundError, ValueError) as e:
                console.print(f"[bold red]❌ Configuration Error:[/bold red] {e}")
            except Exception as e:
                console.print(f"[bold red]❌ An unexpected error occurred:[/bold red] {e}")
            finally:
                if server:
                    server.stop_server()

    def _run_transcription_phase(self, gpu_setup: GPUEnvironmentManager, audios_paths: list[Path]) -> list[FileData]:
        from waveredact.factories.whisper_factory import WhisperFactory
        
        whisper_factory = WhisperFactory(gpu_setup)
        whisper_model = whisper_factory.build()

        transcribe_serv = TranscribeService(whisper_model)

        file_data: list[FileData] = []

        for filedata in transcribe_serv.transcribe_batch(audios_paths):
            console.print(f"[success]Processed audio {filedata.file_path}[/success]")
            console.print(f"{filedata.full_text}\n")
            file_data.append(filedata)

        del whisper_model
        del transcribe_serv
        self._memory_manager.clean_memory()

        return file_data
    
    def _setup_optional_llm(self, gpu_setup: GPUEnvironmentManager) -> tuple[GGUFModel | None, LlamaServerService | None]:
        model, server = None, None

        if self.config.use_llm:
            from waveredact.factories.llm_factory import LLMFactory
            from waveredact.services.llama_server import LlamaServerService
    
            llm_factory = LLMFactory(self._memory_manager, self._levels_setter, self.SERVER_PORT)
            model, model_name = llm_factory.build()
    
            try:
                server = LlamaServerService(
                    model_name,
                    server_port=self.SERVER_PORT,
                    device=gpu_setup.device,
                )
                server.start_server()
            except Exception as exc:
                logger.warning(
                    "LLM server unavailable, continuing without LLM: %s", exc
                )
                model = None
                server = None

        return model, server

    def _build_privacy_pipeline(self, llm_model: GGUFModel | None) -> DataPrivacyPipeline:
        from waveredact.factories.gliner_factory import GlinerFactory
        from waveredact.pipeline.extractors.gliner_extractor import GlinerExtractor
        from waveredact.pipeline.extractors.regex_extractor import RegexExtractor
        from waveredact.pipeline.privacy_pipeline import DataPrivacyPipeline

        gliner_factory = GlinerFactory(target_labels=self._levels_setter.target_labels)
        gliner_model = gliner_factory.build()
        
        gliner_extractor = GlinerExtractor(
            gliner_model, self._levels_setter.target_labels, 0.5
        )
        
        regex_extractor = RegexExtractor(self._levels_setter.target_labels)
        

        return  DataPrivacyPipeline(
            simple_extractors=[regex_extractor, gliner_extractor],
            llm_extractors=[llm_model] if llm_model else [],
        )

    def _redact_single_audio(
        self,
        file_data: FileData,
        audio_manager: IOAudioManager,
        privacy_pipeline: DataPrivacyPipeline,
        compliance_manager: ComplianceManager,
        use_llm: bool,
    ) -> RedactResult:
        """Collante tra Chunker, Orchestrator, AudioCensor e ComplianceManager."""
        from waveredact.audio.audio_censor import AudioCensor, AudioMaskTypes
        from waveredact.pipeline.orchestrator import Orchestrator
        if not self.config.auto:
            console.print(f"[success]\nAnalyzing audio {file_data.file_path}...[/success]")

        index_word, index_interval = file_data.to_word_and_interval_maps()
        
        chunks = self._chunker.chunk_text(index_word)
        
        mappers = [ChunkMapper(chunk) for chunk in chunks]
        
        orchestrator = Orchestrator(
            index_word_pair=index_word,
            mappers=mappers,
            data_pipeline=privacy_pipeline,
            use_llm=use_llm,
            interactive_mode=not self.config.auto,
            approval_callback=self.approval_callback,
        )
        
        full_idx_labels = orchestrator.run_audio_chunks()
        full_idx = sorted(full_idx_labels.keys())
        sensitive_words = [index_word[idx] for idx in full_idx]
        
        censor_manager = AudioCensor(index_interval, full_idx)
        if self.config.mode == "beep":
            censor_mode = AudioMaskTypes.BEEP
        else:
            censor_mode = AudioMaskTypes.SILENCE
        
        audio, input_path, output_path = censor_manager.censor_file(
            str(file_data.file_path), mode=censor_mode
        )
        path = audio_manager.save_censored(audio, input_path, output_path)
        
        merged_redactions = compliance_manager.merge_redactions(full_idx, index_interval, full_idx_labels)

        if self._progress_bar:
            self._progress_bar.update(1)
        
        return RedactResult(
            filename=file_data.file_path.name,
            censored_path=path,
            sensitive_words=sensitive_words,
            redactions=merged_redactions,
        )
