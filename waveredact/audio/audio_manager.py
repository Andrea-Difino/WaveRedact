import logging
import os
from pathlib import Path

from waveredact.utils.console import console

logger = logging.getLogger(__name__)

class IOAudioManager:
    """
    Manage input and output of audio files from the specified directory.

    Attributes:
        SUPPORTED_EXTENSIONS - Set of supported audio file formats
        path                 - Absolute path to the audio directory
        is_file              - Boolean value to check if is file or not
    """
    

    def __init__(self, input_path: str = "audio", is_file: bool = False):
        self.SUPPORTED_EXTENSIONS = {'.mp3', '.wav', '.flac', '.m4a', '.ogg'}

        path_obj = Path(input_path)
        if not path_obj.is_absolute():
            path_obj = Path.cwd() / input_path
            
        self.is_file = is_file
        self.path = str(path_obj)
        
        if not self.is_file:
            path_obj.mkdir(parents=True, exist_ok=True)

    def get_audio(self) -> list[Path]:
        """
        Retrieve a list of supported audio files from the audio directory,
        or a single file if initialized with a file path.

        Return:
            List of Path objects for the found audio files
        """
        path_obj = Path(self.path)
        files_to_check = []
        
        if self.is_file:
            files_to_check = [path_obj] if path_obj.exists() else []
        else:
            files_to_check = path_obj.glob("*") if path_obj.exists() else []
            files_to_check = [file for file in files_to_check]

        return self._file_extension_check(files_to_check)

    def _file_extension_check(self, files_paths: list[Path]) -> list[Path]:
        checked_paths: list[Path] = []

        for file_path in files_paths:

            if not file_path.is_file():
                continue

            extension = file_path.suffix.lower()
            
            if extension not in self.SUPPORTED_EXTENSIONS:
                console.print(f"[warning]⚠️ File ignored (Format not supported): {file_path.name}[/warning]")
                continue
            
            checked_paths.append(file_path)

        return checked_paths

    def save_censored(self, audio, input_path: str, output_dir: str) -> str:
        """
        Export the censored audio segment to a file.

        Params:
            audio       - Processed AudioSegment object
            input_path  - Original input file path
            output_dir  - Directory where the file should be saved

        Return:
            Path to the saved file
        """
        
        filename = os.path.basename(input_path)
        name_without_extension, extension = os.path.splitext(filename)
        output_filename = f"{name_without_extension}_censored{extension}"
        output_path = os.path.join(output_dir, output_filename)

        format_export = extension.replace(".", "")

        if format_export == "m4a":
            format_export = "ipod"

        try:
            audio.export(output_path, format=format_export)
        except Exception as e:
            if format_export == "ogg":
                console.print("[warning]⚠️ Missing codec libvorbis. Using libopus[/warning]")
                audio.export(output_path, format="ogg", codec="libopus")
            else:
                console.print(f"[error]❌ Exportation error ({e}). Using .wav[/error]")
                base_name = os.path.splitext(output_path)[0]
                fallback_path = f"{base_name}.wav"
                audio.export(fallback_path, format="wav")
                output_path = fallback_path
        
        console.print(f"[success]✅ File saved: {output_path}[/success]\n")
        return output_path
