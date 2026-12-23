"""Play files together without the interface: python -m kroup.audio.play FILE..."""

import sys
import time

from .client import EngineClient
from .loader import TrackError, load_track


def main(paths):
    client = EngineClient()
    tracks = []
    try:
        for path in paths:
            try:
                tracks.append(load_track(path, tracks[0].rate if tracks else None))
            except TrackError as error:
                print(f"{path}: {error}", file=sys.stderr)
        if not tracks:
            return 1
        rate = tracks[0].rate
        client.set_tracks(tracks, rate)
        client.play()
        started = False
        while client.playing or not started:
            started = started or client.playing
            errors = client.poll()
            if errors:
                print(*errors, sep="\n", file=sys.stderr)
                return 1
            print(f"\r{client.position / rate:7.1f} s, "
                  f"{client.underruns} dropouts", end="", flush=True)
            time.sleep(0.05)
        print()
        return 0
    except KeyboardInterrupt:
        print()
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
