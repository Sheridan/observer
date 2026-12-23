import os

import yaml


def test_logfile_match_is_delivered_and_read_position_is_stored(observer, pseudo_bot_api,
                                                                rendered_message, wait_until):
    """A line pre-written before startup is delivered once and the read position is persisted."""
    log_line = 'ALERT 42: disk almost full\n'
    log_file = observer.log_file_path()
    with open(log_file, 'w') as stream:
        stream.write(log_line)
    # Seed the rule's read position with 0 so the first scan sees the line
    # written before the process starts; without it the input seeks to the
    # end of the file and the pre-written line would be skipped silently.
    storage_file = os.path.join(observer.storage_folder, 'input_logfile.yaml')
    with open(storage_file, 'w') as stream:
        yaml.safe_dump({'positions': {'test_rule': 0}}, stream)
    config_path = observer.write_config(inputs={
        'logfile': {
            'rules': [{
                'name': 'test_rule',
                'path': log_file,
                'match': {'positive': r'^ALERT (?P<code>\w+): (?P<detail>.+)$'},
                'outputs': ['main'],
            }],
        },
    })
    observer.start(config_path)

    # The startup liveness message plus exactly one delivery for the matched line.
    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 2)
    assert len(pseudo_bot_api.send_message_posts()) == 2
    rule_name, fields = rendered_message(pseudo_bot_api.send_message_posts()[1]['form']['text'])
    assert rule_name == 'test_rule'
    assert fields['full_message'] == 'ALERT 42: disk almost full'
    assert fields['identifier'] == 'unset'
    assert fields['code'] == '42'
    assert fields['detail'] == 'disk almost full'

    def stored_position():
        with open(storage_file) as stream:
            state = yaml.safe_load(stream)
        return state.get('positions', {}).get('test_rule')

    wait_until(lambda: stored_position() == len(log_line))
    assert stored_position() == len(log_line)