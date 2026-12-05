import sys
import termios
import tty

from engine.terminal import make_key_reader, run
from games.sokoban.levels import load_levels
from games.sokoban.session import Session


def main() -> None:
    if not sys.stdin.isatty():
        print("Sokoban must be run in a terminal.", file=sys.stderr)
        sys.exit(1)

    try:
        levels = load_levels()
    except ValueError as e:
        print(f"Error loading levels: {e}", file=sys.stderr)
        sys.exit(1)

    if not levels:
        sys.exit(0)

    session = Session(levels)
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)

    try:
        tty.setcbreak(fd)
        reader = make_key_reader(lambda: sys.stdin.read(1))

        def write(s: str) -> None:
            sys.stdout.write(s)
            sys.stdout.flush()

        run(session, reader, write)
    except KeyboardInterrupt:
        sys.exit(0)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    sys.exit(0)


if __name__ == "__main__":
    main()
