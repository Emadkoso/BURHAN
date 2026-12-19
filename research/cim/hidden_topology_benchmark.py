"""Run the frozen prospective comparison on the hidden-topology generator."""
import json

import prospective_long
from hidden_topology import episode


def run():
    # Reuse the same feature construction, fitting, baselines, horizons,
    # and episode-bootstrap implementation as the preceding stress test.
    prospective_long.episode = episode
    return {str(h): prospective_long.run(h) for h in (15, 20, 30, 50)}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
