import argparse
import json

from . import capture, workflow


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="voice_insights")
    p.add_argument("audio", nargs="?", help="audio file (omit with --record)")
    p.add_argument("--record", type=float, metavar="SECONDS", help="record from microphone first")
    p.add_argument("--talk", action="store_true", help="speak the summary aloud")
    a = p.parse_args(argv)
    path = capture.record(a.record, "capture.wav") if a.record else a.audio
    if not path:
        p.error("give an audio file or --record SECONDS")
    print(json.dumps(workflow.run(path, a.talk), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
