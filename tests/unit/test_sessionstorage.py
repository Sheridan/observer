from observer.configuration import SessionStorage


def test_load_returns_empty_dict_for_missing_file(options, tmp_path):
    """A first run without a storage file starts from empty state instead of failing."""
    options['session_storage']['storage_folder'] = str(tmp_path)
    assert SessionStorage('input', 'logfile').load() == {}


def test_store_and_load_round_trip(options, tmp_path):
    """Stored state comes back from the per-plugin YAML file, surviving fresh instances."""
    options['session_storage']['storage_folder'] = str(tmp_path)
    state = {'positions': {'test': 42}}
    SessionStorage('input', 'logfile').store(state)
    assert (tmp_path / 'input_logfile.yaml').is_file()
    assert SessionStorage('input', 'logfile').load() == state