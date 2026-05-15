"""Compatibility wrapper for NBA model training.

New sport-specific training code lives under ``sports/<sport>/``.
"""

from sports.nba.train_model import *  # noqa: F401,F403
from sports.nba.train_model import main


if __name__ == "__main__":
    main()
