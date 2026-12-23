from observer.input.base import InputPlugin


def build_plugin(options, rules, plugin_name='test_input'):
    """Instantiate an input plugin over the injected options with the given rules.

    The output router is unused by rule matching, so no router is wired in.
    """
    options['input'][plugin_name] = {'rules': rules}
    return InputPlugin(None, plugin_name)


def test_positive_match_returns_captures_and_rule_name(options):
    """A matching rule yields the named captures plus the matched rule's name."""
    plugin = build_plugin(options, [{
        'name': 'new_session',
        'match': {'positive': r'^Started Session (?P<session_id>\S+) of user (?P<user>\w+)$'},
    }])
    result = plugin.match_rules('Started Session abc123 of user alice')
    assert result is not None
    assert result['data']['session_id'] == 'abc123'
    assert result['data']['user'] == 'alice'
    assert result['data']['rule_name'] == 'new_session'


def test_negative_pattern_suppresses_a_positive_match(options):
    """A negative pattern hit anywhere in the text rejects the match."""
    plugin = build_plugin(options, [{
        'name': 'disk',
        'match': {'positive': r'^disk error', 'negative': r'minor'},
    }])
    assert plugin.match_rules('disk error: minor scratch') is None
    assert plugin.match_rules('disk error: fatal failure') is not None


def test_empty_negative_pattern_compiles_to_none(options):
    """An empty or missing negative pattern leaves the rule without a negative filter."""
    plugin = build_plugin(options, [
        {'name': 'empty', 'match': {'positive': '^x', 'negative': ''}},
        {'name': 'missing', 'match': {'positive': '^y'}},
    ])
    assert plugin._rules[0]['pattern']['negative'] is None
    assert plugin._rules[1]['pattern']['negative'] is None


def test_match_rules_returns_the_first_matching_rule(options):
    """When several rules match, the first configured one wins."""
    plugin = build_plugin(options, [
        {'name': 'first', 'match': {'positive': r'^event (?P<which>\w+)'}},
        {'name': 'second', 'match': {'positive': r'^event (?P<which>\w+)'}},
    ])
    result = plugin.match_rules('event both')
    assert result['data']['rule_name'] == 'first'


def test_make_rule_name_sanitizes_text(options):
    """Rule names are lowercased with non-alphanumeric runs collapsed to underscores."""
    plugin = build_plugin(options, [])
    assert plugin.make_rule_name('High CPU > 90%') == 'high_cpu_90_'