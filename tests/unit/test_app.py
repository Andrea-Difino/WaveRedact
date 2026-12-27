from unittest.mock import MagicMock

from waveredact.app import AppConfig, WaveRedactApplication


class TestWaveRedactApplication:
    def test_app_config_initialization(self):
        config = AppConfig(
            level="base",
            auto=True,
            use_llm=False,
            mode="beep",
            file="test.mp3",
            folder=None,
            custom_labels=None
        )
        assert config.level == "base"
        assert config.auto is True
        assert config.use_llm is False
        assert config.mode == "beep"
        assert config.file == "test.mp3"
        assert config.folder is None
        assert config.custom_labels is None
        assert config.server_port == 8080

    def test_app_initialization(self):
        config = AppConfig(
            level="base",
            auto=True,
            use_llm=False,
            mode="beep",
            file="test.mp3",
            folder=None,
            custom_labels=None
        )
        callback = MagicMock()
        app = WaveRedactApplication(config=config, approval_callback=callback)
        
        assert app.config == config
        assert app.approval_callback == callback

    
