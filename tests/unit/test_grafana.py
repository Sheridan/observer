import json

from observer.input import InputGrafana


def build_grafana_input(options, fake_router, outputs=('main',)):
    """Instantiate the grafana input over the injected options, delivering to the fake router."""
    options['input']['grafana'] = {'outputs': list(outputs)}
    return InputGrafana(fake_router)


def post_alert(grafana, **alert_fields):
    """Deliver an alert payload to the webhook handler the way the HTTP server does."""
    alert = {'ruleName': 'Test rule', 'message': 'something happened', 'evalMatches': []}
    alert.update(alert_fields)
    grafana.webhook(json.dumps(alert).encode())


def test_alert_without_eval_matches_produces_one_message(options, fake_router):
    """A plain alert is delivered once with a derived rule name and a composed full message."""
    grafana = build_grafana_input(options, fake_router)
    post_alert(grafana, ruleName='High CPU > 90%', message='cpu is high')
    assert len(fake_router.deliveries) == 1
    delivery = fake_router.deliveries[0]
    message = delivery['message']
    assert delivery['targets'] == ['main']
    assert message['rule_name'] == 'high_cpu_90_'
    assert message['full_message'] == '[High CPU > 90%] cpu is high'
    assert 'evalMatches' not in message


def test_alert_with_eval_matches_produces_one_message_per_match(options, fake_router):
    """Each eval match becomes its own message carrying its matched fields and no evalMatches."""
    grafana = build_grafana_input(options, fake_router)
    post_alert(grafana, ruleName='Disk pressure', message='disk is filling up', evalMatches=[
        {'metric': 'cpu', 'value': 95},
        {'metric': 'mem', 'value': 80, 'tags': {'host': 'srv1', 'zone': 'eu'}},
    ])
    messages = [delivery['message'] for delivery in fake_router.deliveries]
    assert len(messages) == 2
    first, second = messages
    assert first['matched_metric'] == 'cpu'
    assert first['matched_value'] == 95
    assert 'matched_tag_host' not in first
    assert second['matched_metric'] == 'mem'
    assert second['matched_value'] == 80
    assert second['matched_tag_host'] == 'srv1'
    assert second['matched_tag_zone'] == 'eu'
    assert all('evalMatches' not in message for message in messages)