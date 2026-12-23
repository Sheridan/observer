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


def test_single_alert_payload_is_delivered_with_derived_rule_name_and_message(
        observer, pseudo_bot_api, webhook_port, post_alert, unified_alert,
        rendered_message, wait_until):
    """One alert renders one message whose rule name and full message derive from the alert's fields."""
    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 1)

    post_alert(webhook_port, alerts=[unified_alert('High CPU > 90%', 'cpu is high')])

    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 2)
    assert len(pseudo_bot_api.send_message_posts()) == 2
    rule_name, fields = rendered_message(pseudo_bot_api.send_message_posts()[1]['form']['text'])
    assert rule_name == 'high_cpu_90_'
    assert fields['full_message'] == '[High CPU > 90%] cpu is high'
    assert fields['labels'] == {'alertname': 'High CPU > 90%'}
    assert 'alerts' not in fields


def test_multi_alert_payload_fans_out_into_one_delivery_per_alert(
        observer, pseudo_bot_api, webhook_port, post_alert, unified_alert,
        rendered_message, wait_until):
    """A POST carrying two alerts delivers one rendered message per alert, each with the group context."""
    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 1)

    post_alert(webhook_port,
               alerts=[
                   unified_alert('High CPU > 90%', 'cpu is high'),
                   unified_alert('Disk pressure', 'disk is filling up', status='resolved'),
               ],
               commonLabels={'team': 'blue'})

    # Both events are buffered together and reach the Bot API as one merged batch: a single
    # request carrying both renderings separated by the separator line.
    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 2)
    assert len(pseudo_bot_api.send_message_posts()) == 2
    merged_text = pseudo_bot_api.send_message_posts()[1]['form']['text']
    first_part, second_part = merged_text.split('\n➿\n')
    first_name, first = rendered_message(first_part)
    second_name, second = rendered_message(second_part)
    assert first_name == 'high_cpu_90_'
    assert second_name == 'disk_pressure'
    assert first['full_message'] == '[High CPU > 90%] cpu is high'
    assert second['full_message'] == '[Disk pressure] disk is filling up'
    assert first['status'] == 'firing'
    assert second['status'] == 'resolved'
    assert first['commonLabels'] == {'team': 'blue'}
    assert second['commonLabels'] == {'team': 'blue'}
    # Neither rendering carries the alerts array nor any field the legacy format derived.
    for fields in (first, second):
        assert 'alerts' not in fields
        assert 'evalMatches' not in fields
        assert 'matched_metric' not in fields
        assert 'matched_value' not in fields
        assert not any(key.startswith('matched_tag_') for key in fields)


def test_resolved_alert_is_delivered(observer, pseudo_bot_api, webhook_port, post_alert,
                                     unified_alert, rendered_message, wait_until):
    """An alert whose status is resolved reaches the Bot API like any other alert."""
    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 1)

    post_alert(webhook_port, alerts=[unified_alert('Old problem', 'all clear', status='resolved')])

    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 2)
    assert len(pseudo_bot_api.send_message_posts()) == 2
    rule_name, fields = rendered_message(pseudo_bot_api.send_message_posts()[1]['form']['text'])
    assert rule_name == 'old_problem'
    assert fields['status'] == 'resolved'
    assert fields['full_message'] == '[Old problem] all clear'