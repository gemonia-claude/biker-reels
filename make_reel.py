import sys

from reelgen.story import run

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python make_reel.py scripts/story_001.json")
    run(sys.argv[1])
