"""All tests for mac_cleanup_py.config."""

import tempfile
from pathlib import Path
from typing import IO, Callable, Optional

import pytest
import toml
from _pytest.capture import CaptureFixture
from _pytest.monkeypatch import MonkeyPatch
from inquirer.errors import EndOfInput  # pyright: ignore [reportMissingTypeStubs, reportUnknownVariableType]
from readchar import key

from mac_cleanup.config import Config, ConfigFile


@pytest.fixture(scope="session")
def user_output() -> list[str]:
    """Set dummy user output."""

    return [f"test{num}" for num in range(2)]


@pytest.fixture(scope="session")
def dummy_module() -> Callable[..., None]:
    """Dummy module for calling modules in __call__"""

    return lambda: None


@pytest.fixture(scope="session")
def dummy_prompt(user_output: list[str]) -> Callable[[list[str]], None]:
    """Dummy prompt for inquirer (args are needed for params being provided to inquirer)"""

    def inner(*args: list[str] | bool) -> None:  # noqa
        raise EndOfInput(user_output)

    return inner


@pytest.fixture(scope="session")
def dummy_key() -> Callable[..., str]:
    """Dummy key press for inquirer."""

    return lambda: key.ENTER


class TestConfig:
    @pytest.mark.parametrize("enabled", [1, 2])
    def test_init_enabled_modules(self, enabled: int):
        """Test loading list of enabled modules in :class:`mac_cleanup.config.Config`"""

        # Set list of dummy modules
        enabled_modules = [f"test{num}" for num in range(enabled)]

        # Create dummy ConfigFile
        test_config = ConfigFile(enabled=enabled_modules, custom_path=None)

        with tempfile.NamedTemporaryFile(mode="w+") as f:
            # Write dummy file
            toml.dump(test_config, f)

            # Flush from buffer
            f.flush()
            # Move pointer to start of file
            f.seek(0)

            # Get tmp file path
            config_path = Path(f.name)
            # Load config from dummy file
            config = Config(config_path_=config_path)

        # Assert that dummy modules loaded
        assert len(config.get_config_data.get("enabled")) == len(enabled_modules)

    @pytest.mark.parametrize("custom_path", [None, "/test"])
    def test_init_custom_path(self, custom_path: Optional[str]):
        """Test custom path being set in :class:`mac_cleanup.config.Config`"""

        # Create dummy ConfigFile
        test_config = ConfigFile(enabled=["test"], custom_path=custom_path)

        with tempfile.NamedTemporaryFile(mode="w+") as f:
            # Write dummy file
            toml.dump(test_config, f)

            # Flush from buffer
            f.flush()
            # Move pointer to start of file
            f.seek(0)

            # Get tmp file path
            config_path = Path(f.name)
            # Load config from dummy file
            config = Config(config_path_=config_path)

        # Assert that custom path is correct
        assert config.get_custom_path == custom_path

    @staticmethod
    def config_call_final_checks(
        config: Config,
        configuration_prompted: bool,
        file_context: IO[str],
        capsys: CaptureFixture[str],
        monkeypatch: MonkeyPatch,
        user_output: list[str],
        dummy_module: Callable[..., None],
        dummy_prompt: Callable[..., None],
        dummy_key: Callable[..., str],
    ):
        """Final tests for :class:`mac_cleanup.config.Config` launching configuration on being empty
        or user prompted configuration.
        """

        # Simulate dummy modules are legit
        for out in user_output:
            monkeypatch.setitem(config.get_modules, out, dummy_module)

        # Simulate user input to enable a module
        monkeypatch.setattr("inquirer.render.console._checkbox.Checkbox.process_input", dummy_prompt)
        monkeypatch.setattr("readchar.readkey", dummy_key)

        # Check error being raised on configuration prompt
        if configuration_prompted:
            with pytest.raises(SystemExit):
                config(configuration_prompted=configuration_prompted)

            # Get stdout
            captured_stdout = capsys.readouterr().out
        else:
            config(configuration_prompted=configuration_prompted)

            # Get stdout
            captured_stdout = capsys.readouterr().out

            # Check message on empty config
            assert "Modules not configured" in captured_stdout

        # Flush from buffer (new config)
        file_context.flush()
        # Move pointer to start of file
        file_context.seek(0)

        # Check legend being printed to user
        assert "Enable" in captured_stdout
        assert "Confirm" in captured_stdout
        assert "Controls" in captured_stdout

        # Check modules list being printed to user
        assert "Active modules" in captured_stdout

        # Check that the config file was written correctly
        config_data = ConfigFile(**toml.load(file_context))

        # Check new config is correct
        assert config.get_config_data.get("enabled") == config_data.get("enabled") == user_output

    def test_call_configuration_prompted(
        self,
        user_output: list[str],
        dummy_module: Callable[..., None],
        dummy_prompt: Callable[[list[str]], None],
        dummy_key: Callable[..., str],
        capsys: CaptureFixture[str],
        monkeypatch: MonkeyPatch,
    ):
        """Test for configuration being prompted by user in :class:`mac_cleanup.config.Config`"""

        # Create dummy ConfigFile
        test_config = ConfigFile(enabled=["test"], custom_path=None)

        with tempfile.NamedTemporaryFile(mode="w+") as f:
            # Write dummy config to tmp file
            toml.dump(test_config, f)

            # Flush from buffer
            f.flush()
            # Move pointer to start of file
            f.seek(0)

            # Get tmp file path
            config_path = Path(f.name)
            # Load config with tmp path
            config = Config(config_path_=config_path)

            # Check default state
            assert config.get_config_data.get("enabled") == ConfigFile(**toml.load(f)).get("enabled") == ["test"]

            # Launch final check
            self.config_call_final_checks(
                config=config,
                configuration_prompted=True,
                file_context=f,
                capsys=capsys,
                monkeypatch=monkeypatch,
                user_output=user_output,
                dummy_module=dummy_module,
                dummy_prompt=dummy_prompt,
                dummy_key=dummy_key,
            )

    def test_call_with_no_config(
        self,
        user_output: list[str],
        dummy_module: Callable[..., None],
        dummy_prompt: Callable[[list[str]], None],
        dummy_key: Callable[..., str],
        capsys: CaptureFixture[str],
        monkeypatch: MonkeyPatch,
    ):
        """Test :class:`mac_cleanup.config.Config` being called with an empty configuration."""

        # Create empty config
        test_config: dict[str, list[str] | Optional[str]] = dict()

        with tempfile.NamedTemporaryFile(mode="w+") as f:
            # Write dummy config to tmp file
            toml.dump(test_config, f)

            # Flush from buffer
            f.flush()
            # Move pointer to start of file
            f.seek(0)

            # Get tmp file path
            config_path = Path(f.name)
            # Load config with tmp path
            config = Config(config_path_=config_path)

            # Check default state
            assert config.get_config_data.get("enabled") is ConfigFile(**toml.load(f)).get("enabled") is None

            # Launch final check
            self.config_call_final_checks(
                config=config,
                configuration_prompted=False,
                file_context=f,
                capsys=capsys,
                monkeypatch=monkeypatch,
                user_output=user_output,
                dummy_module=dummy_module,
                dummy_prompt=dummy_prompt,
                dummy_key=dummy_key,
            )

    @pytest.mark.parametrize("custom_path", ["~/Documents/my-custom-modules", None])
    def test_configure_custom_path(self, custom_path: Optional[str], monkeypatch: MonkeyPatch):
        """Test custom path being set by user prompt in :class:`mac_cleanup.config.Config`"""

        # Set default custom modules path
        default_path = "~/Documents/mac-cleanup/"

        # Dummy user input
        dummy_input: Callable[..., str] = lambda: custom_path if custom_path else ""

        with tempfile.NamedTemporaryFile(mode="w+") as f:
            # Get tmp file path
            config_path = Path(f.name)
            # Load config from dummy file
            config = Config(config_path)

            # Simulate user input with custom path
            monkeypatch.setattr("builtins.input", dummy_input)

            # Check set_custom_path exits from cleaner
            with pytest.raises(SystemExit):
                # Call for custom path configuration
                config.set_custom_path()

            # Flush from buffer
            f.flush()
            # Move pointer to start of file
            f.seek(0)

            if not custom_path:
                custom_path = default_path

            custom_path = Path(custom_path).expanduser().as_posix()

            # Check that the custom path was written to the config file
            config_data = ConfigFile(**toml.load(f))

        assert config_data.get("custom_path") == custom_path

    def test_init_decode_error(
        self,
        user_output: list[str],
        dummy_prompt: Callable[[list[str]], None],
        dummy_key: Callable[..., str],
        capsys: CaptureFixture[str],
        monkeypatch: MonkeyPatch,
    ):
        """Test toml decode error on init of :class:`mac_cleanup.config.Config`"""

        # Simulate writing config without writing it
        dummy_write: Callable[[Config], None] = lambda cfg_self: None

        # Simulate decode error
        def dummy_load(f: Path):  # noqa
            raise toml.TomlDecodeError("test", "test", 0)

        monkeypatch.setattr("toml.load", dummy_load)

        # Protect against writing config
        monkeypatch.setattr("mac_cleanup.config.Config._Config__write", dummy_write)

        # Simulate user input to enable a modules
        monkeypatch.setattr("inquirer.render.console._checkbox.Checkbox.process_input", dummy_prompt)
        monkeypatch.setattr("readchar.readkey", dummy_key)

        # Load empty config
        config = Config(Path(""))

        # Check new config is correct
        assert config.get_config_data.get("enabled") == user_output

        # Get stdout
        captured_stdout = capsys.readouterr().out

        # Check message on empty config or decode error
        assert "Modules not configured" in captured_stdout

    def test_call_with_custom_modules(self, capsys: CaptureFixture[str], monkeypatch: MonkeyPatch):
        """Test loading of custom modules in :class:`mac_cleanup.config.Config`"""

        from inspect import getsource

        # Clear default modules list
        dummy_load_default: Callable[[Config], None] = lambda cfg_self: None

        # Dummy module with output to stdout
        def dummy_module() -> None:
            print("dummy_module_output")  # noqa: T201  # print in tests is ok

        # Get dummy module name
        dummy_module_name = dummy_module.__code__.co_name

        with tempfile.NamedTemporaryFile(mode="w+", suffix=".py") as f:
            # Get tmp module path
            tmp_module_path = Path(f.name)

            # Simulate loading of default modules
            monkeypatch.setattr("mac_cleanup.config.Config._Config__load_default", dummy_load_default)

            # Simulate config read
            def dummy_read(self: Config) -> ConfigFile:  # noqa
                return ConfigFile(enabled=[dummy_module_name], custom_path=tmp_module_path.parent.as_posix())

            # Simulate dummy module in enabled
            monkeypatch.setattr("mac_cleanup.config.Config._Config__read", dummy_read)

            # Write dummy_module to tmp path
            f.write(getsource(dummy_module).strip())

            # Flush from buffer
            f.flush()
            # Move pointer to start of file
            f.seek(0)

            # Load config from dummy file
            config = Config(Path(""))

            # Call config
            config(configuration_prompted=False)

        # Get stdout
        captured_stdout = capsys.readouterr().out

        # Check message on empty config or decode error
        assert "dummy_module_output" in captured_stdout

        # Check custom_path is correct
        assert config.get_config_data.get("custom_path") == config.get_custom_path == tmp_module_path.parent.as_posix()

        # Check enabled modules
        assert config.get_config_data.get("enabled") == [dummy_module_name]

    def test_call_faulty_modules(self, monkeypatch: MonkeyPatch):
        """Test faulty (deleted) modules in configuration of :class:`mac_cleanup.config.Config`"""

        # Create dummy modules list
        modules_list = {"test": lambda: None}

        # Simulate modules list
        def dummy_load_default(cfg_self: Config) -> None:
            cfg_self.get_modules.update(modules_list)

        # Simulate loading of default modules
        monkeypatch.setattr("mac_cleanup.config.Config._Config__load_default", dummy_load_default)

        # Create config
        test_config = ConfigFile(enabled=["test2"], custom_path=None)

        with tempfile.NamedTemporaryFile(mode="w+") as f:
            # Write config to tmp file
            toml.dump(test_config, f)

            # Flush from buffer
            f.flush()
            # Move pointer to start of file
            f.seek(0)

            # Get tmp file path
            config_path = Path(f.name)
            # Load config with tmp path
            config = Config(config_path_=config_path)

            # Call config
            config(configuration_prompted=False)

        # Check modules list
        assert config.get_modules == modules_list

        # Check enabled modules
        assert len(config.get_config_data.get("enabled")) == 0

    def test_none_modules_selected(
        self, dummy_key: Callable[..., str], capsys: CaptureFixture[str], monkeypatch: MonkeyPatch
    ):
        """Test modules configuration with none being selected in
        :class:`mac_cleanup.config.Config`
        """

        # Dummy Config read with error
        def dummy_read(self: Config):  # noqa
            raise FileNotFoundError

        # Simulate error (to launch configuration)
        monkeypatch.setattr("mac_cleanup.config.Config._Config__read", dummy_read)

        # Set enabled modules (on 2-nd prompt call)
        enabled_modules = ["test"]

        # Dummy prompt for inquirer with different output on first call and later calls
        # (args are needed for params being provided to inquirer)
        def dummy_prompt(*args: list[str] | bool) -> None:  # noqa
            selection: list[str]

            if not hasattr(dummy_prompt, "called"):
                dummy_prompt.called = True  # pyright: ignore [reportFunctionMemberAccess]
                selection = list()
            else:
                selection = enabled_modules
            raise EndOfInput(selection)

        # Simulate user input to enable a module
        monkeypatch.setattr("inquirer.render.console._checkbox.Checkbox.process_input", dummy_prompt)
        monkeypatch.setattr("readchar.readkey", dummy_key)

        with tempfile.NamedTemporaryFile(mode="w+") as f:
            # Get tmp file path
            config_path = Path(f.name)
            # Load config with tmp path
            config = Config(config_path_=config_path)

        # Get stdout
        captured_stdout = capsys.readouterr().out

        # Check message on empty input
        assert "Config cannot be empty. Enable some modules" in captured_stdout

        # Check new config from second input
        assert config.get_config_data.get("enabled") == enabled_modules

    @pytest.mark.parametrize("verbose", [True, False])
    def test_configure_descriptions_hint(self, verbose: bool, capsys: CaptureFixture[str], monkeypatch: MonkeyPatch):
        """Test configuration screen hints at -v only when descriptions are hidden."""

        monkeypatch.setattr("mac_cleanup.parser.args.verbose", verbose)
        monkeypatch.setattr("inquirer.prompt", lambda *args, **kwargs: {"modules": ["xcode"]})  # pyright: ignore

        with tempfile.NamedTemporaryFile(mode="w+") as f:
            toml.dump(ConfigFile(enabled=["xcode"], custom_path=None), f)
            f.flush()

            config = Config(config_path_=Path(f.name))

            with pytest.raises(SystemExit):
                config(configuration_prompted=True)

        captured_stdout = capsys.readouterr().out

        assert "Controls" in captured_stdout
        assert ("to see what each module cleans" in captured_stdout) is not verbose

    @pytest.mark.parametrize("verbose", [True, False])
    def test_configure_verbose_descriptions(self, verbose: bool, monkeypatch: MonkeyPatch):
        """Test inline module descriptions in configuration screen of :class:`mac_cleanup.config.Config`"""

        from inquirer.questions import TaggedValue  # pyright: ignore [reportMissingTypeStubs]

        from mac_cleanup.console import console

        # Wide terminal to avoid truncation
        monkeypatch.setattr(console, "_width", 200)

        # Simulate verbose flag
        monkeypatch.setattr("mac_cleanup.parser.args.verbose", verbose)

        # Dummy modules with and without description
        def described():  # pragma: no cover
            """Clear described cache.

            Extra details.
            """

        def undescribed():  # pragma: no cover
            pass

        captured_choices: list[object] = list()

        # Dummy prompt capturing shown choices
        def dummy_prompt(questions: list[object], **kwargs: bool) -> dict[str, list[str]]:  # noqa
            captured_choices.extend(questions[0].choices)  # pyright: ignore
            return {"modules": ["described"]}

        monkeypatch.setattr("inquirer.prompt", dummy_prompt)

        with tempfile.NamedTemporaryFile(mode="w+") as f:
            # Write dummy config
            toml.dump(ConfigFile(enabled=["described"], custom_path=None), f)
            f.flush()

            config = Config(config_path_=Path(f.name))

            # Replace default modules with dummy ones
            config.get_modules.clear()
            config.get_modules.update(described=described, undescribed=undescribed)

            with pytest.raises(SystemExit):
                config(configuration_prompted=True)

        # Get labels and values shown in configuration screen
        labels = [str(choice) for choice in captured_choices]
        values = [getattr(choice, "value", choice) for choice in captured_choices]

        # Values (saved in config) are always module names
        assert values == ["described", "undescribed"]

        if verbose:
            assert all(isinstance(choice, TaggedValue) for choice in captured_choices)
            assert labels == ["described: Clear described cache.", "undescribed"]
        else:
            assert labels == ["described", "undescribed"]

        # Selected module saved by name
        assert config.get_config_data["enabled"] == ["described"]

    def test_configure_verbose_descriptions_truncated(self, monkeypatch: MonkeyPatch):
        """Test long module descriptions are cut to fit one terminal line."""

        from mac_cleanup.console import console

        # Narrow terminal
        width = 30
        monkeypatch.setattr(console, "_width", width)

        # Simulate verbose flag
        monkeypatch.setattr("mac_cleanup.parser.args.verbose", True)

        def long_module():  # pragma: no cover
            """Clear a very long list of caches that will never fit into a small terminal window."""

        captured_choices: list[object] = list()

        # Dummy prompt capturing shown choices
        def dummy_prompt(questions: list[object], **kwargs: bool) -> dict[str, list[str]]:  # noqa
            captured_choices.extend(questions[0].choices)  # pyright: ignore
            return {"modules": ["long_module"]}

        monkeypatch.setattr("inquirer.prompt", dummy_prompt)

        with tempfile.NamedTemporaryFile(mode="w+") as f:
            toml.dump(ConfigFile(enabled=["long_module"], custom_path=None), f)
            f.flush()

            config = Config(config_path_=Path(f.name))

            config.get_modules.clear()
            config.get_modules.update(long_module=long_module)

            with pytest.raises(SystemExit):
                config(configuration_prompted=True)

        label = str(captured_choices[0])

        # Label fits into terminal with checkbox prefix and is marked as cut
        assert len(label) <= width - 8
        assert label.startswith("long_module: Clear")
        assert label.endswith("…")


def test_default_modules_have_descriptions():
    """Test every default module has a one-line description for configuration screen."""

    from inspect import getmembers, isfunction

    from mac_cleanup import default_modules

    modules = getmembers(default_modules, isfunction)

    assert modules
    for name, module in modules:
        assert Config.get_module_description(module), f"Module {name} has no description"
