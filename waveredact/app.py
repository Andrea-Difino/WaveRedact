import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from waveredact.audio.audio_censor import AudioCensor, AudioMaskTypes
from waveredact.audio.audio_manager import IOAudioManager
from waveredact.config.level import LevelSetter
from waveredact.core.gpu_setup import GPUEnvironmentManager
from waveredact.core.memory_manager import MemoryManager
from waveredact.factories.gliner_factory import GlinerFactory
from waveredact.factories.llm_factory import LLMFactory
from waveredact.factories.whisper_factory import WhisperFactory
from waveredact.pipeline.chunk import Chunker
from waveredact.pipeline.extractors.gliner_extractor import GlinerExtractor
from waveredact.pipeline.extractors.regex_extractor import RegexExtractor
from waveredact.pipeline.mapper import ChunkMapper
from waveredact.pipeline.orchestrator import Orchestrator
from waveredact.pipeline.privacy_pipeline import DataPrivacyPipeline
from waveredact.services.compliance import ComplianceManager
from waveredact.services.transcribe import FileData, TranscribeService
from waveredact.utils.console import console

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class AppConfig:
    level: str
    auto: bool
    use_llm: bool
    mode: str
    file: str | None
    folder: str | None
    custom_labels: str | None
    server_port: int = 8080


@dataclass(slots=True)
class RedactResult:
    filename: str
    censored_path: str
    sensitive_words: list[str]
    redactions: list[dict]


class WaveRedactApplication:
    def __init__(
        self,
        config: AppConfig,
        approval_callback: Callable[[list[str]], bool] | None = None,
    ):
        self.config = config
        self.approval_callback = approval_callback

        self.chunker = Chunker()
        self.memory_manager = MemoryManager()
        self.gpu_setup = GPUEnvironmentManager()

        self.SERVER_PORT = config.server_port

    def run(self) -> list[RedactResult]:

        self.gpu_setup.ensure_gpu_ready()

        if self.config.file:
            audio_manager = IOAudioManager(input_path=self.config.file, is_file=True)
        else:
            audio_manager = IOAudioManager(input_path=self.config.folder, is_file=False)  # type: ignore

        audios = audio_manager.get_audio()
        if not audios:
            console.print(
                "[warning]⚠️ There's no audio to process. Terminating process...[/warning]"
            )
            return []

        transcriptions = self._run_transcription_phase(audios)

        model = None
        server = None

        levels_setter = LevelSetter(
            not self.config.auto,
            level_name=self.config.level,
            custom_label_file=self.config.custom_labels,
        )

        if self.config.use_llm:
            from waveredact.services.llama_server import LlamaServerService

            llm_factory = LLMFactory(self.memory_manager, levels_setter, self.SERVER_PORT)
            model, model_name = llm_factory.build()

            try:
                server = LlamaServerService(
                    model_name,
                    server_port=self.SERVER_PORT,
                    device=self.gpu_setup.device,
                )
                server.start_server()
            except Exception as exc:
                logger.warning(
                    "LLM server unavailable, continuing without LLM: %s", exc
                )
                model = None
                server = None

        try:
            gliner_factory = GlinerFactory(target_labels=levels_setter.target_labels)
            gliner_model = gliner_factory.build()

            gliner_extractor = GlinerExtractor(
                gliner_model, levels_setter.target_labels, 0.5
            )

            regex_extractor = RegexExtractor(levels_setter.target_labels)

            privacy_pipeline = DataPrivacyPipeline(
                simple_extractors=[regex_extractor, gliner_extractor],
                llm_extractor=model,
            )

            results: list[RedactResult] = []

            for file_data in transcriptions:
                index_word, index_interval = file_data.to_word_and_interval_maps()

                chunks = self.chunker.chunk_text(index_word)

                mappers = [ChunkMapper(chunk) for chunk in chunks]

                orchestrator = Orchestrator(
                    index_word_pair=index_word,
                    mappers=mappers,
                    data_pipeline=privacy_pipeline,
                    use_llm=self.config.use_llm and model is not None,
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

                merged_redactions = []
                current_redaction = None

                for idx in full_idx:
                    start_sec, end_sec = index_interval[idx]
                    entity_type = full_idx_labels.get(idx, "UNKNOWN")

                    if current_redaction is None:
                        current_redaction = {
                            "start_sec": start_sec,
                            "end_sec": end_sec,
                            "entity_type": entity_type,
                        }
                    else:
                        if current_redaction["entity_type"] == entity_type and (
                            start_sec - current_redaction["end_sec"] < 0.5
                        ):
                            current_redaction["end_sec"] = end_sec
                        else:
                            merged_redactions.append(current_redaction)
                            current_redaction = {
                                "start_sec": start_sec,
                                "end_sec": end_sec,
                                "entity_type": entity_type,
                            }
                if current_redaction:
                    merged_redactions.append(current_redaction)

                results.append(
                    RedactResult(
                        filename=file_data.file_path.name,
                        censored_path=path,
                        sensitive_words=sensitive_words,
                        redactions=merged_redactions,
                    )
                )

            if results:
                import os

                first_censored_dir = os.path.dirname(results[0].censored_path)
                compliance_manager = ComplianceManager()
                compliance_path = os.path.join(
                    first_censored_dir,
                    f"compliance_{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}.json",
                )
                compliance_manager.generate_report(results, compliance_path)
                console.print(
                    f"📄 [success]Compliance report saved at {compliance_path}[/success]"
                )

            return results
        except (FileNotFoundError, ValueError) as e:
            console.print(f"[bold red]❌ Configuration Error:[/bold red] {e}")
            return []
        except Exception as e:
            console.print(f"[bold red]❌ An unexpected error occurred:[/bold red] {e}")
            return []
        finally:
            if server:
                server.stop_server()

    def _run_transcription_phase(self, audios_paths: list[Path]) -> list[FileData]:
        whisper_factory = WhisperFactory(self.gpu_setup)
        whisper_model = whisper_factory.build()

        transcribe_serv = TranscribeService(whisper_model)

        file_data: list[FileData] = []

        for filedata in transcribe_serv.transcribe_batch(audios_paths):
            console.print(f"[success]Processed audio {filedata.file_path}[/success]")
            console.print(f"Complete sentence: [info]{filedata.full_text}[/info]\n")
            file_data.append(filedata)

        del whisper_model
        del transcribe_serv
        self.memory_manager.clean_memory()

        return file_data
