from observer.configuration import NetProxy


def test_proxy_url_with_credentials_is_percent_encoded(options):
    """Configured user and password are percent-encoded into the proxy URL."""
    options['proxy'] = {
        'enabled': True,
        'type': 'socks5',
        'host': '10.0.0.1',
        'port': 1080,
        'user': 'us er',
        'pass': 'p@ss:w0rd',
    }
    prepared_url = 'socks5://us%20er:p%40ss%3Aw0rd@10.0.0.1:1080'
    assert NetProxy().requests_proxy() == {'http': prepared_url, 'https': prepared_url}


def test_proxy_url_without_credentials(options):
    """Without credentials the proxy URL carries only type, host, and port."""
    options['proxy'] = {'enabled': True, 'type': 'http', 'host': 'proxy.local', 'port': 3128}
    prepared_url = 'http://proxy.local:3128'
    assert NetProxy().requests_proxy() == {'http': prepared_url, 'https': prepared_url}


def test_disabled_proxy_yields_empty_dict(options):
    """With the proxy disabled, requests go direct and no proxy settings are built."""
    options['proxy'] = {'enabled': False, 'host': 'unused', 'port': 1}
    assert NetProxy().requests_proxy() == {}