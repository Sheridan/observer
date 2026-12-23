import requests


def test_pseudo_bot_api_records_posts(pseudo_bot_api):
    """A POST to the fixture is recorded with its path and form fields, and answered ok."""
    response = requests.post(
        pseudo_bot_api.base_url + '/botFakeToken/sendMessage',
        data={'chat_id': '1001', 'text': 'hello'},
        timeout=5,
    )
    assert response.status_code == 200
    assert response.json()['ok'] is True
    recorded = pseudo_bot_api.send_message_posts()
    assert len(recorded) == 1
    assert recorded[0]['path'] == '/botFakeToken/sendMessage'
    assert recorded[0]['form'] == {'chat_id': '1001', 'text': 'hello'}