# Module entry point for `python -m observer`. The path to the
# configuration file is expected as the first command-line argument.
from observer import Observer


if __name__ == '__main__':
    Observer().threaded()