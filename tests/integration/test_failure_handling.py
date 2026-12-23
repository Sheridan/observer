def test_delivery_failures_are_non_fatal(observer, pseudo_bot_api, wait_for_webhook,
                                         post_alert, rendered_message, wait_until):
    """A failing Bot API keeps the observer alive and later deliveries succeed again."""
    pseudo_bot_api.set_response(500)
    webhook_port = observer.free_port()
    config_path = observer.write_config(inputs={
        'grafana': {
            'listen': {'interface': '127.0.0.1', 'port': webhook_port},
            'outputs': ['main'],
        },
    })
    observer.start(config_path)
    wait_for_webhook(webhook_port)

    # The startup liveness delivery also meets the 500 response and is
    # recorded as a failed attempt like every other Bot API call.
    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 1)

    post_alert(webhook_port, ruleName='Failing alert', message='first alert')

    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 2)
    assert observer.is_running()
    failed_attempt = pseudo_bot_api.send_message_posts()[1]
    assert failed_attempt['response_status'] == 500
    rule_name, failed_fields = rendered_message(failed_attempt['form']['text'])
    assert rule_name == 'failing_alert'
    assert failed_fields['full_message'] == '[Failing alert] first alert'

    pseudo_bot_api.set_response(200)
    post_alert(webhook_port, ruleName='Recovered alert', message='second alert')

    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 3)
    assert observer.is_running()
    delivered = pseudo_bot_api.send_message_posts()[2]
    assert delivered['response_status'] == 200
    _, recovered_fields = rendered_message(delivered['form']['text'])
    assert recovered_fields['full_message'] == '[Recovered alert] second alert'