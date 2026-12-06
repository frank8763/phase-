"""Execute the original route reference with the one registered refresh."""
import sys

from refresh import bind,mover


if __name__ == "__main__":
    bind(sys.argv[1].replace("-","_"))
    mover.main()
