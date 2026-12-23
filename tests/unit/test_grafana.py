import json

from observer.input import InputGrafana


def build_grafana_input(options, fake_router, outputs=('main',)):
    """Instantiate the grafana input over the injected options, delivering to the fake router."""
    options['input']['grafana'] = {'outputs': list(outputs)}
    return InputGrafana(fake_router)


def unified_alert(alertname, **alert_fields):
    """Build one unified-format alert carrying the given alertname and a summary annotation, overridable per call."""
    alert = {
        'labels': {'alertname': alertname},
        'annotations': {'summary': 'something happened'},
    }
    alert.update(alert_fields)
    return alert


def unified_payload(alerts, **group_fields):
    """Build a unified-alerting webhook payload: the given alerts plus overridable group fields."""
    payload = {'receiver': 'webhook', 'orgId': 1, 'status': 'firing', 'alerts': alerts}
    payload.update(group_fields)
    return payload


def post_payload(grafana, payload):
    """Deliver a payload to the webhook handler the way the HTTP server does and return its answer."""
    return grafana.webhook(json.dumps(payload).encode())


def test_invalid_json_body_is_rejected(options, fake_router):
    """A body that is not valid JSON is answered with 400 and creates no event."""
    grafana = build_grafana_input(options, fake_router)
    assert grafana.webhook(b'not json at all') == 400
    assert fake_router.deliveries == []


def test_payload_without_alerts_is_rejected(options, fake_router):
    """A JSON object without a non-empty alerts array is answered with 400 and creates no event."""
    grafana = build_grafana_input(options, fake_router)
    assert post_payload(grafana, {'receiver': 'webhook'}) == 400
    assert fake_router.deliveries == []


def test_alert_without_alertname_is_rejected(options, fake_router):
    """A payload where any alert lacks labels.alertname is answered with 400 and creates no event."""
    grafana = build_grafana_input(options, fake_router)
    nameless_alert = {'labels': {'team': 'blue'}, 'annotations': {'summary': 'no name here'}}
    payload = unified_payload([unified_alert('Good alert'), nameless_alert])
    assert post_payload(grafana, payload) == 400
    assert fake_router.deliveries == []


def test_grouped_payload_fans_out_into_one_event_per_alert(options, fake_router):
    """Each alerts[] entry becomes its own delivered event, regardless of its status."""
    grafana = build_grafana_input(options, fake_router)
    payload = unified_payload([
        unified_alert('High CPU'),
        unified_alert('Disk pressure', status='resolved'),
    ])
    post_payload(grafana, payload)
    assert len(fake_router.deliveries) == 2
    assert all(delivery['targets'] == ['main'] for delivery in fake_router.deliveries)


def test_events_inherit_group_fields_overridden_by_the_alerts_own_fields(options, fake_router):
    """Every event carries the group context; an alert's status wins over the group's, and no event carries alerts."""
    grafana = build_grafana_input(options, fake_router)
    payload = unified_payload(
        [unified_alert('High CPU'), unified_alert('Disk pressure', status='resolved')],
        commonLabels={'team': 'blue'},
    )
    post_payload(grafana, payload)
    assert len(fake_router.deliveries) == 2
    first, second = (delivery['message'] for delivery in fake_router.deliveries)
    assert first['commonLabels'] == {'team': 'blue'}
    assert second['commonLabels'] == {'team': 'blue'}
    # The first alert has no status of its own and inherits the group's; the second overrides it.
    assert first['status'] == 'firing'
    assert second['status'] == 'resolved'
    assert all('alerts' not in message for message in (first, second))


def test_rule_name_and_full_message_derive_from_the_alert_fields(options, fake_router):
    """rule_name comes from labels.alertname through normalization; full_message prefers the summary over the description."""
    grafana = build_grafana_input(options, fake_router)
    alert = unified_alert('High CPU > 90%',
                          annotations={'summary': 'cpu is high', 'description': 'ignored here'})
    post_payload(grafana, unified_payload([alert]))
    message = fake_router.deliveries[0]['message']
    assert message['rule_name'] == 'high_cpu_90_'
    assert message['full_message'] == '[High CPU > 90%] cpu is high'


def test_full_message_falls_back_to_description_without_a_usable_summary(options, fake_router):
    """Without a non-empty summary the full message uses the alert's description instead."""
    grafana = build_grafana_input(options, fake_router)
    alert = unified_alert('Disk pressure', annotations={'summary': '', 'description': 'disk is filling up'})
    post_payload(grafana, unified_payload([alert]))
    message = fake_router.deliveries[0]['message']
    assert message['full_message'] == '[Disk pressure] disk is filling up'


def test_resolved_alert_is_delivered_like_firing(options, fake_router):
    """An alert with status resolved is delivered as an event just like a firing one."""
    grafana = build_grafana_input(options, fake_router)
    payload = unified_payload([unified_alert('Old problem', status='resolved')])
    post_payload(grafana, payload)
    assert len(fake_router.deliveries) == 1
    message = fake_router.deliveries[0]['message']
    assert message['status'] == 'resolved'
    assert message['rule_name'] == 'old_problem'