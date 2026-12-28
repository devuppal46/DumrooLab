"""Run the hackathon question against the normalized private database."""

import argparse
import json

from privacy.access import CountService
from .cohort import CHALLENGE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diagnosis", help="SNOMED code, any diagnosis date")
    parser.add_argument("--ingredient", help="Generic drug ingredient")
    parser.add_argument("--min-age-at-first-use", type=int, help="Minimum age on the first drug date")
    parser.add_argument("--lab-code", help="Numeric lab code")
    parser.add_argument("--lab-above", type=float, help="Exclusive threshold in the normalized lab unit")
    overrides = {key: value for key, value in vars(parser.parse_args()).items() if value is not None}
    result = CountService().count(CHALLENGE | overrides)
    print(json.dumps(result))
    if result["status"] not in {"ok", "suppressed"}:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
