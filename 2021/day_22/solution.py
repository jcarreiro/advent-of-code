import argparse
import numpy as np
import re

def clamp(x, lo, hi):
    assert lo <= hi
    return min(hi, max(x, lo))
    
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input_file", type=argparse.FileType())
    args = parser.parse_args()
    print(args)

    reactor = np.zeros((101, 101, 101), dtype=bool)

    # print(reactor.astype(int))
    
    for line in args.input_file:
        line = line.strip()
        
        # print(line)

        # The line should be of the form:
        #
        #   (on|off) x=N..N,y=N..N,z=N..N
        #
        # We assume numbers can be negative, etc.
        m = re.match(r"(on|off) x=(-?\d+)..(-?\d+),y=(-?\d+)..(-?\d+),z=(-?\d+)..(-?\d+)", line)

        # print(m)
        # print(m.groups())

        cmd = m[1]
        bounds = [int(m[i]) for i in range(2, 8)]
        
        print(cmd, bounds)

        assert cmd == "on" or cmd == "off"

        # We can ignore any cubes outside the region [-50, 50] (on each axis)
        # for now.
        if any(-50 <= x <= 50 for x in bounds):
            # The indices in the reboot steps should be in the interval [-50,
            # 50], but the indices in our numpy array go from [0, 100], so we
            # need to adjust the inputs here.
            bounds = [x + 50 for x in bounds]
            
            print(f"Adjusted bounds: {bounds}")
            
            xs = slice(bounds[0], bounds[1] + 1)
            ys = slice(bounds[2], bounds[3] + 1)
            zs = slice(bounds[4], bounds[5] + 1)
            reactor[xs, ys, zs] = bool(cmd == "on")
            # print(reactor)
        else:
            print("Cube is outside region; skipped.")

        print(f"After step, {np.count_nonzero(reactor)} cubes are on.")

if __name__ == "__main__":
    main()
