"""Execute the unchanged V2518 native-zero worker with the new frozen scope."""
from runpy import run_path

from dispatch import OLD_WORKER


if __name__ == "__main__":
    run_path(str(OLD_WORKER), run_name="__main__")
