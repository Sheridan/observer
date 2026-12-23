import pytest
from jinja2 import Environment
from jinja2.exceptions import TemplateNotFound

from observer.formatter.template_loader import FallbackFileSystemLoader


@pytest.fixture
def templates_folder(tmp_path):
    """An empty templates folder for the loader under test."""
    folder = tmp_path / 'templates'
    folder.mkdir()
    return folder


@pytest.fixture
def loader(templates_folder):
    """A fallback-chain loader serving the empty templates folder."""
    return FallbackFileSystemLoader(str(templates_folder))


def write_template(templates_folder, filename, content):
    """Create one template file under the templates folder, making parent directories."""
    path = templates_folder / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def test_chain_prefers_plugin_rule_template(loader, templates_folder):
    """With a plugin bound, the plugin's rule-specific template wins over every other position."""
    loader.output_plugin.set('telegram')
    write_template(templates_folder, 'telegram/my_rule.j2', 'plugin-rule')
    write_template(templates_folder, 'my_rule.j2', 'global-rule')
    write_template(templates_folder, 'telegram/default.j2', 'plugin-default')
    write_template(templates_folder, 'default.j2', 'global-default')
    assert loader.resolve('my_rule') == str(templates_folder / 'telegram' / 'my_rule.j2')


def test_chain_falls_back_to_global_rule_template(loader, templates_folder):
    """Without the plugin's rule template, the global rule template is resolved."""
    loader.output_plugin.set('telegram')
    write_template(templates_folder, 'my_rule.j2', 'global-rule')
    write_template(templates_folder, 'telegram/default.j2', 'plugin-default')
    assert loader.resolve('my_rule') == str(templates_folder / 'my_rule.j2')


def test_chain_falls_back_to_plugin_default(loader, templates_folder):
    """Without any rule template, the plugin's default template is resolved."""
    loader.output_plugin.set('telegram')
    write_template(templates_folder, 'telegram/default.j2', 'plugin-default')
    write_template(templates_folder, 'default.j2', 'global-default')
    assert loader.resolve('my_rule') == str(templates_folder / 'telegram' / 'default.j2')


def test_chain_falls_back_to_global_default(loader, templates_folder):
    """Without any more specific template, the global default template is resolved."""
    loader.output_plugin.set('telegram')
    write_template(templates_folder, 'default.j2', 'global-default')
    assert loader.resolve('my_rule') == str(templates_folder / 'default.j2')


def test_chain_without_plugin_skips_plugin_positions(loader, templates_folder):
    """With no plugin bound, only the global rule and default positions are candidates."""
    loader.output_plugin.set('')
    write_template(templates_folder, 'my_rule.j2', 'global-rule')
    write_template(templates_folder, 'default.j2', 'global-default')
    assert loader.candidate_names('my_rule') == ['my_rule.j2', 'default.j2']
    assert loader.resolve('my_rule') == str(templates_folder / 'my_rule.j2')


def test_include_name_resolves_through_the_chain(loader, templates_folder):
    """An include name is resolved by the same chain, preferring the plugin's template."""
    loader.output_plugin.set('telegram')
    write_template(templates_folder, 'header.j2', 'global-header')
    write_template(templates_folder, 'telegram/header.j2', 'plugin-header')
    assert loader.resolve('header') == str(templates_folder / 'telegram' / 'header.j2')


def test_resolve_lists_attempted_paths_when_nothing_exists(loader, templates_folder):
    """When no chain position exists, resolution fails naming every path it tried."""
    loader.output_plugin.set('telegram')
    with pytest.raises(TemplateNotFound) as error:
        loader.resolve('missing')
    message = str(error.value)
    assert 'missing' in message
    assert str(templates_folder / 'telegram' / 'missing.j2') in message
    assert str(templates_folder / 'default.j2') in message


def test_get_source_trims_the_template(loader, templates_folder):
    """The loader strips surrounding whitespace from the template source it returns."""
    loader.output_plugin.set('telegram')
    write_template(templates_folder, 'default.j2', '\n  hello world  \n\n')
    source, filename, uptodate = loader.get_source(Environment(), 'default')
    assert source == 'hello world'
    assert filename == str(templates_folder / 'default.j2')
    assert uptodate() is True