from observer.configuration import ConfigParser


def write_config(tmp_path, content):
    """Write a YAML configuration file and return its path."""
    path = tmp_path / 'config.yaml'
    path.write_text(content)
    return str(path)


def test_minimal_config_gets_proxy_and_debug_defaults(tmp_path):
    """A config without proxy and debug sections runs with both disabled."""
    config = ConfigParser(write_config(tmp_path, 'input: {}\n')).load()
    assert config['proxy'] == {'enabled': False}
    assert config['debug'] is False


def test_proxy_without_enabled_key_defaults_to_enabled(tmp_path):
    """A present proxy section without an enabled key is treated as enabled."""
    config = ConfigParser(write_config(tmp_path, 'proxy:\n  host: 10.0.0.1\n  port: 1080\n')).load()
    assert config['proxy']['enabled'] is True