import datetime
import json

import pytest
from jinja2.exceptions import UndefinedError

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
    write_template(templates_folder, 'telegram/my_rule.j2', 'plugin-rule')
    write_template(templates_folder, 'my_rule.j2', 'global-rule')
    write_template(templates_folder, 'telegram/default.j2', 'plugin-default')
    write_template(templates_folder, 'default.j2', 'global-default')
    assert Formatter().format(make_message()) == 'plugin-rule'


def test_global_rule_template_used_without_plugin_rule(templates_folder):
    """Without a plugin-specific rule template, the global rule template is used."""
    write_template(templates_folder, 'my_rule.j2', 'global-rule')
    write_template(templates_folder, 'telegram/default.j2', 'plugin-default')
    write_template(templates_folder, 'default.j2', 'global-default')
    assert Formatter().format(make_message()) == 'global-rule'


def test_plugin_default_template_used_without_rule_templates(templates_folder):
    """Without any rule template, the plugin's default template is used."""
    write_template(templates_folder, 'telegram/default.j2', 'plugin-default')
    write_template(templates_folder, 'default.j2', 'global-default')
    assert Formatter().format(make_message()) == 'plugin-default'


def test_global_default_template_is_the_last_resort(templates_folder):
    """Without any more specific template, the global default template is used."""
    write_template(templates_folder, 'default.j2', 'global-default')
    assert Formatter().format(make_message()) == 'global-default'


def test_field_expression_is_substituted(templates_folder):
    """A `{{ field }}` expression renders the matching event field's value."""
    write_template(templates_folder, 'default.j2', 'Hello {{ user }}!')
    assert Formatter().format(make_message(user='alice')) == 'Hello alice!'


def test_timestamp_is_a_datetime_the_template_formats(templates_folder):
    """The timestamp reaches the template as a datetime for `.strftime` formatting."""
    write_template(templates_folder, 'default.j2', "{{ timestamp.strftime('%Y.%m.%d %H:%M:%S') }}")
    assert Formatter().format(make_message(user='alice')) == '2026.12.23 14:05:09'


def test_all_renders_fields_as_sorted_indented_json_without_timestamp(templates_folder):
    """`_all_` becomes a sorted, indented JSON dump of every field except the timestamp."""
    write_template(templates_folder, 'default.j2', '{{ _all_ }}')
    message = make_message(user='alice', extra=42)
    expected_fields = {key: value for key, value in message.items() if key != 'timestamp'}
    assert Formatter().format(message) == json.dumps(expected_fields, sort_keys=True, indent=4)


def test_non_string_field_values_render_in_text_form(templates_folder):
    """Numbers, booleans, and nested structures render through Jinja2 coercion without error."""
    write_template(templates_folder, 'default.j2', '{{ count }}|{{ flag }}|{{ data }}')
    message = make_message(count=42, flag=True, data={'a': 1})
    assert Formatter().format(message) == "42|True|{'a': 1}"


def test_missing_field_fails_rendering(templates_folder):
    """Referencing a field the event does not contain raises instead of rendering empty text."""
    write_template(templates_folder, 'default.j2', '{{ absent_field }}')
    with pytest.raises(UndefinedError):
        Formatter().format(make_message(user='alice'))


def test_defined_test_guards_an_optional_field(templates_folder):
    """An `is defined` guard renders whether or not the optional field is present."""
    write_template(templates_folder, 'default.j2',
                   'user={% if user is defined %}{{ user }}{% else %}none{% endif %}')
    formatter = Formatter()
    assert formatter.format(make_message(user='alice')) == 'user=alice'
    assert formatter.format(make_message()) == 'user=none'


def test_format_does_not_mutate_the_caller_message(templates_folder):
    """Rendering leaves the caller's dict untouched, so repeat deliveries still render fully."""
    write_template(templates_folder, 'default.j2', '{{ rule_name }} {{ _all_ }}')
    message = make_message(user='alice')
    snapshot = dict(message)
    formatter = Formatter()
    first_render = formatter.format(message)
    assert message == snapshot
    assert formatter.format(message) == first_render


def test_include_directive_is_resolved_through_the_chain(templates_folder):
    """A `{% include "name" %}` directive renders the referenced template in place."""
    write_template(templates_folder, 'default.j2', 'main {% include "header" %} end')
    write_template(templates_folder, 'header.j2', 'HEADER-{{ user }}')
    assert Formatter().format(make_message(user='alice')) == 'main HEADER-alice end'


def test_include_names_resolve_with_plugin_precedence(templates_folder):
    """An include resolves through the chain, preferring the current plugin's template."""
    write_template(templates_folder, 'default.j2', '{% include "header" %}')
    write_template(templates_folder, 'header.j2', 'GLOBAL-{{ user }}')
    write_template(templates_folder, 'telegram/header.j2', 'PLUGIN-{{ user }}')
    assert Formatter().format(make_message(user='alice')) == 'PLUGIN-alice'


def test_recursive_includes_are_resolved(templates_folder):
    """Includes nest recursively, each resolved through the chain during rendering."""
    write_template(templates_folder, 'default.j2', 'start {% include "middle" %} end')
    write_template(templates_folder, 'middle.j2', 'mid {% include "deep" %} mid')
    write_template(templates_folder, 'deep.j2', 'DEEP-{{ user }}')
    assert Formatter().format(make_message(user='alice')) == 'start mid DEEP-alice mid end'