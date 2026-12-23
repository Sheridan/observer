def test_startup_delivers_alive_message_to_every_target(observer, pseudo_bot_api, wait_until):
    """On startup every room of every configured target receives the liveness message."""
    config_path = observer.write_config(
        inputs={'grafana': {'listen': {'interface': '127.0.0.1', 'port': observer.free_port()}}},
        targets=[
            {'name': 'main', 'rooms': ['1001']},
            {'name': 'ops', 'rooms': ['2001', '2002']},
        ],
    )
    observer.start(config_path)
    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) >= 3)
    messages = pseudo_bot_api.send_message_posts()
    assert len(messages) == 3
    assert {post['form']['chat_id'] for post in messages} == {'1001', '2001', '2002'}
    for post in messages:
        assert 'I am alive' in post['form']['text']