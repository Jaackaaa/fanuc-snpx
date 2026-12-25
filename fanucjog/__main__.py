import argparse

from .robot import Robot
from .server import serve


def main():
    ap = argparse.ArgumentParser(prog="fanucjog")
    ap.add_argument("--robot", default="10.31.150.249")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--max-speed", type=int, default=25)
    args = ap.parse_args()
    serve(Robot(args.robot, max_speed=args.max_speed), port=args.port)


if __name__ == "__main__":
    main()
