import pytest


@pytest.fixture
def webhook_port(observer, wait_for_webhook):
    """Start the observer with a grafana input on a free port and wait for webhook readiness."""
    port = observer.free_port()
    config_path = observer.write_config(inputs={
        'grafana': {
            'listen': {'interface': '127.0.0.1', 'port': port},
            'outputs': ['main'],
        },
    })
    observer.start(config_path)
    wait_for_webhook(port)
    return port


def test_alert_without_eval_matches_is_delivered_once(observer, pseudo_bot_api, webhook_port,
                                                      post_alert, rendered_message, wait_until):
    """A plain alert produces exactly one sendMessage with the rendered template content."""
    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 1)

    post_alert(webhook_port, ruleName='High CPU > 90%', message='cpu is high')

    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 2)
    assert len(pseudo_bot_api.send_message_posts()) == 2
    rule_name, fields = rendered_message(pseudo_bot_api.send_message_posts()[1]['form']['text'])
    assert rule_name == 'high_cpu_90_'
    assert fields['full_message'] == '[High CPU > 90%] cpu is high'
    assert fields['ruleName'] == 'High CPU > 90%'
    assert 'evalMatches' not in fields


def test_alert_with_eval_matches_is_split_per_match(observer, pseudo_bot_api, webhook_port,
                                                    post_alert, rendered_message, wait_until):
    """Each eval match renders its own message; the batch delivers them merged in arrival order."""
    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 1)

    post_alert(webhook_port, ruleName='Disk pressure', message='disk is filling up', evalMatches=[
        {'metric': 'cpu', 'value': 95},
        {'metric': 'mem', 'value': 80, 'tags': {'host': 'srv1'}},
    ])

    # Both split messages are buffered together and reach the Bot API as one merged
    # batch: a single request carrying both renderings separated by the separator line.
    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 2)
    assert len(pseudo_bot_api.send_message_posts()) == 2
    merged_text = pseudo_bot_api.send_message_posts()[1]['form']['text']
    first_part, second_part = merged_text.split('\n➿\n')
    _, first = rendered_message(first_part)
    _, second = rendered_message(second_part)
    assert first['matched_metric'] == 'cpu'
    assert first['matched_value'] == 95
    assert 'matched_tag_host' not in first
    assert second['matched_metric'] == 'mem'
    assert second['matched_value'] == 80
    assert second['matched_tag_host'] == 'srv1'
    assert 'evalMatches' not in first
    assert 'evalMatches' not in second