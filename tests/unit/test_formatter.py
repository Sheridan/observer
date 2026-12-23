import datetime
import json

import pytest

from observer.formatter import Formatter


@pytest.fixture
def templates_folder(options, tmp_path):
    """An empty templates folder, already wired into the injected formatter options."""
    folder = tmp_path / 'templates'
    folder.mkdir()
    return folder


def write_template(templates_folder, filename, content):
    """Create one template file under the templates folder, making parent directories."""
    path = templates_folder / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content + '\n')


def make_message(**fields):
    """A delivery-ready message dict with a deterministic timestamp and plugin markers."""
    message = {
        'rule_name': 'my_rule',
        'output_plugin_name': 'telegram',
        'timestamp': datetime.datetime(2026, 12, 23, 14, 5, 9),
    }
    message.update(fields)
    return message


def test_plugin_rule_template_wins(templates_folder):
    """The most specific template position takes precedence over every other one."""
    write_template(templates_folder, 'telegram/my_rule.tpl', 'plugin-rule')
    write_template(templates_folder, 'my_rule.tpl', 'global-rule')
    write_template(templates_folder, 'telegram/default.tpl', 'plugin-default')
    write_template(templates_folder, 'default.tpl', 'global-default')
    assert Formatter().format(make_message()) == 'plugin-rule'


def test_global_rule_template_used_without_plugin_rule(templates_folder):
    """Without a plugin-specific rule template, the global rule template is used."""
    write_template(templates_folder, 'my_rule.tpl', 'global-rule')
    write_template(templates_folder, 'telegram/default.tpl', 'plugin-default')
    write_template(templates_folder, 'default.tpl', 'global-default')
    assert Formatter().format(make_message()) == 'global-rule'


def test_plugin_default_template_used_without_rule_templates(templates_folder):
    """Without any rule template, the plugin's default template is used."""
    write_template(templates_folder, 'telegram/default.tpl', 'plugin-default')
    write_template(templates_folder, 'default.tpl', 'global-default')
    assert Formatter().format(make_message()) == 'plugin-default'


def test_global_default_template_is_the_last_resort(templates_folder):
    """Without any more specific template, the global default template is used."""
    write_template(templates_folder, 'default.tpl', 'global-default')
    assert Formatter().format(make_message()) == 'global-default'


def test_include_directive_is_expanded(templates_folder):
    """An {include X} directive is replaced by the referenced template's content."""
    write_template(templates_folder, 'default.tpl', 'main {$user} {include header} end')
    write_template(templates_folder, 'header.tpl', 'HEADER-{$user}')
    assert Formatter().format(make_message(user='alice')) == 'main alice HEADER-alice end'


def test_timestamp_parts_and_plain_fields_are_substituted(templates_folder):
    """Timestamp components, the full timestamp, and plain fields render from the message."""
    write_template(templates_folder, 'default.tpl',
                   '{$Y}-{$m}-{$d} {$H}:{$M}:{$S}|{$timestamp}|{$user}|{$host}')
    result = Formatter().format(make_message(user='alice', host='testhost'))
    assert result == '2026-12-23 14:05:09|2026.12.23 14:05:09|alice|testhost'


def test_all_placeholder_renders_remaining_fields_as_json(templates_folder):
    """The __all__ placeholder becomes a sorted, indented JSON dump without the timestamp."""
    write_template(templates_folder, 'default.tpl', '{$__all__}')
    message = make_message(user='alice', extra=42)
    expected_fields = {key: value for key, value in message.items() if key != 'timestamp'}
    assert Formatter().format(message) == json.dumps(expected_fields, sort_keys=True, indent=4)


def test_format_does_not_mutate_the_caller_message(templates_folder):
    """Rendering leaves the caller's dict untouched, so repeat deliveries still render fully."""
    write_template(templates_folder, 'default.tpl', '{$rule_name} {$__all__}')
    message = make_message(user='alice')
    snapshot = dict(message)
    formatter = Formatter()
    first_render = formatter.format(message)
    assert message == snapshot
    assert formatter.format(message) == first_render