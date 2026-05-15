"""Compatibility wrapper for the NBA combined model.

New sport-specific model code lives under ``sports/<sport>/``.
"""

from sports.nba.combined_model import *  # noqa: F401,F403
from sports.nba.combined_model import main


if __name__ == "__main__":
    main()
