import os

import yaml

# Two fake bot tokens for the multi-bot rotation scenario; the pseudo Bot API accepts any token.
BOT_TOKENS = ['integration-bot-one', 'integration-bot-two']


def test_buffered_messages_merge_and_rotate_across_tokens(observer, pseudo_bot_api,
                                                          rendered_message, wait_until):
    """Two buffered messages reach the Bot API as one merged batch, alternating over both bots."""
    # Two matching lines pre-written before startup land in one input scan, so both
    # messages are buffered back-to-back and share a single flush.
    log_file = observer.log_file_path()
    with open(log_file, 'w') as stream:
        stream.write('ALERT 1: first buffered message\nALERT 2: second buffered message\n')
    storage_file = os.path.join(observer.storage_folder, 'input_logfile.yaml')
    with open(storage_file, 'w') as stream:
        yaml.safe_dump({'positions': {'merge_rule': 0}}, stream)
    config_path = observer.write_config(
        inputs={
            'logfile': {
                'rules': [{
                    'name': 'merge_rule',
                    'path': log_file,
                    'match': {'positive': r'^ALERT (?P<code>\w+): (?P<detail>.+)$'},
                    'outputs': ['main'],
                }],
            },
        },
        targets=[{'name': 'main', 'rooms': ['1001', '1002']}],
        tokens=BOT_TOKENS,
    )
    observer.start(config_path)

    # Startup liveness covers both rooms (two immediate calls), then the merged batch
    # covers them again: four Bot API calls alternating across the two tokens.
    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 4)
    posts = pseudo_bot_api.send_message_posts()
    assert [post['token'] for post in posts] == [
        BOT_TOKENS[0], BOT_TOKENS[1], BOT_TOKENS[0], BOT_TOKENS[1],
    ]

    # Both rooms receive the same merged text: the two rendered messages in arrival
    # order, separated by the default separator on its own line.
    assert posts[2]['form']['text'] == posts[3]['form']['text']
    first_part, second_part = posts[2]['form']['text'].split('\n➿\n')
    _, first = rendered_message(first_part)
    _, second = rendered_message(second_part)
    assert first['code'] == '1'
    assert first['detail'] == 'first buffered message'
    assert second['code'] == '2'
    assert second['detail'] == 'second buffered message'

    assert len(pseudo_bot_api.send_message_posts_for_token(BOT_TOKENS[0])) == 2
    assert len(pseudo_bot_api.send_message_posts_for_token(BOT_TOKENS[1])) == 2