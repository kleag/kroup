"""Entry point.

The audio process re-imports this module when it starts, so nothing heavy
(Qt in particular) may be imported at module level.
"""

import multiprocessing
import sys


def main():
    multiprocessing.freeze_support()
    from kroup.app import run
    sys.exit(run(sys.argv))


if __name__ == "__main__":
    main()
