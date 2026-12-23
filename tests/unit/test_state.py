from observer import st


def test_options_singleton_returns_the_injected_dict(options):
    """Plugins see the fixture's dict through the singleton without any argv setup."""
    assert st.ST.options() is options


def test_fake_router_records_every_delivery(fake_router):
    """Each send_message call lands in the fake router's delivery log."""
    message = {'rule_name': 'smoke'}
    fake_router.send_message(message, ['main'])
    assert fake_router.deliveries == [{'message': message, 'targets': ['main']}]