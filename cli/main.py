import logging
import multiprocessing
import time
import warnings
from pathlib import Path

import click
import questionary
from dotenv import load_dotenv

from waveredact.utils.console import console

project_root = Path(__file__).resolve().parent.parent
env_path = project_root / ".env"
load_dotenv(dotenv_path=env_path)

logger = logging.getLogger(__name__)
FORMAT = "%(asctime)s %(message)s"
logging.basicConfig(datefmt=FORMAT, level=logging.ERROR, force=True)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("gliner").setLevel(logging.WARNING)
logging.getLogger("gliner.model").setLevel(logging.WARNING)
logging.getLogger("transformers").setLevel(logging.ERROR)
logging.getLogger("huggingface_hub").setLevel(logging.WARNING)
warnings.filterwarnings("ignore", category=RuntimeWarning, message=".*this checkpoint ships invalid temperatures.*")

def ask_user_approval(sensitive_words: list[str]) -> bool:
    """
    Callback function used for human approval in interactive_mode.
    """ 
    console.print("\n[warning]These are the sensitive words found without LLM:[/warning]")
    print(sensitive_words)
    return questionary.confirm(
        "Are they all correct? (If NO a LLM will be used)",
        default=True,
        qmark="",
        auto_enter=False
    ).ask()

@click.command()
@click.option(
    '--level', 
    type=click.Choice(['base', 'medium', 'total'], case_sensitive=False), 
    default='total', 
    help='''Level of PII censor. Used only if --auto is applied. Levels:

    \b
    1) Base level: Immediately redact sensitive information that could compromise the security of your accounts or savings. Remove passwords, digital access keys, tokens, and banking
    or credit card details.
    \b
    2) Medium level: It extends Base level to ensure maximum compliance with privacy regulations. It removes any data that could directly identify you or other individuals, such as 
    names, email addresses, phone numbers, and identification documents.
    \b
    3) Total level: Beyond protecting accounts and identities, it eliminates every trace of geographic and temporal context—removing addresses, cities, states, and any dates 
    mentioned in the audio—thereby rendering the conversation completely decontextualized.
    \b
    '''
)
@click.option('--auto', is_flag=True, help='Disable interactive mode (no confirm required).')
@click.option('--use-llm', is_flag=True, help="Execute LLM to maximize precision.")
@click.option('--mode', type=click.Choice(['beep', 'muted'], case_sensitive=False), default='muted', help='Censor mode')
@click.option('--file', type=click.Path(exists=True, dir_okay=False), help='Specific audio file to process.')
@click.option('--folder', type=click.Path(exists=True, file_okay=False), help='Folder containing audio files to process.')
@click.option('--custom-labels', type=click.Path(exists=True, dir_okay=False), help='Specific custom labels file for censor')
def main(level: str, auto: bool, use_llm: bool, mode: str, file: str, folder: str, custom_labels: str) -> None:
    start = time.time()
    if not file and not folder:
        console.print("[error]Error: You must provide either --file or --folder.[/error]")
        return
    if file and folder:
        console.print("[error]Error: You cannot provide both --file and --folder.[/error]")
        return
    
    from waveredact.app import AppConfig, WaveRedactApplication

    config = AppConfig(
        level=level,
        auto=auto,
        use_llm=use_llm,
        mode=mode,
        file=file,
        folder=folder,
        custom_labels=custom_labels
    )

    app = WaveRedactApplication(config=config, approval_callback=ask_user_approval if not auto else None)
    app.run()
    end = time.time()
    console.print("[info]Thanks for using waveredact! 🌊[/info]")
    print(f"Pipeline duration: {end-start:.3f}")

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
    
