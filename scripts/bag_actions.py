#!/usr/bin/env python3
"""Decode the InternNav action sequence from /cmd_vel inside a rosbag2 recording.

The bridge never publishes the action code itself; it publishes the Twist that the
action maps to, for the duration of that action. So the action sequence can be
recovered from /cmd_vel:

    linear.x > 0                 -> 1  FORWARD
    angular.z > 0                -> 2  TURN_LEFT
    angular.z < 0                -> 3  TURN_RIGHT
    all zero                     -> 0  STOP  (also what -1 / 5 WAIT publishes)

Consecutive samples with the same signature are collapsed into one action segment
whose length is the action's execution time.

Usage
-----
    python3 bag_actions.py ~/bags/run_20261125_145546
    python3 bag_actions.py ~/bags/run_20261125_145546 --csv actions.csv --min-seg 0.15
"""

import argparse
import sys

_NAMES = {0: 'STOP', 1: 'FORWARD', 2: 'TURN_LEFT', 3: 'TURN_RIGHT'}
_EPS = 1e-6


def classify(tw):
    if abs(tw.linear.x) > _EPS and abs(tw.angular.z) <= _EPS:
        return 1 if tw.linear.x > 0 else 0
    if abs(tw.angular.z) > _EPS and abs(tw.linear.x) <= _EPS:
        return 2 if tw.angular.z > 0 else 3
    if abs(tw.linear.x) <= _EPS and abs(tw.angular.z) <= _EPS:
        return 0
    return None  # combined twist — bridge never emits this


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('bag')
    ap.add_argument('--topic', default='/cmd_vel')
    ap.add_argument('--min-seg', type=float, default=0.15,
                    help='ignore segments shorter than this many seconds')
    ap.add_argument('--csv', default=None, help='write segment table to this CSV')
    args = ap.parse_args()

    import rosbag2_py
    from rclpy.serialization import deserialize_message
    from rosidl_runtime_py.utilities import get_message

    reader = rosbag2_py.SequentialReader()
    reader.open(
        rosbag2_py.StorageOptions(uri=args.bag, storage_id='mcap'),
        rosbag2_py.ConverterOptions(input_serialization_format='cdr',
                                    output_serialization_format='cdr'))
    reader.set_filter(rosbag2_py.StorageFilter(topics=[args.topic]))

    types = {t.name: t.type for t in reader.get_all_topics_and_types()}
    if args.topic not in types:
        print(f'{args.topic} not in bag; have {sorted(types)}', file=sys.stderr)
        return 1
    mt = get_message(types[args.topic])

    samples = []
    while reader.has_next():
        _t, data, t_ns = reader.read_next()
        msg = deserialize_message(data, mt)
        samples.append((t_ns / 1e9, classify(msg)))

    if not samples:
        print('no /cmd_vel messages', file=sys.stderr)
        return 1

    t0 = samples[0][0]

    # collapse consecutive identical classifications into segments
    segs = []
    cur = None
    for t_abs, code in samples:
        if cur is None or code != cur[0]:
            if cur is not None:
                segs.append((cur[0], cur[1], t_abs))
            cur = (code, t_abs)
    if cur is not None:
        segs.append((cur[0], cur[1], samples[-1][0]))

    kept = [s for s in segs if (s[2] - s[1]) >= args.min_seg]

    print(f'bag      : {args.bag}')
    print(f'topic    : {args.topic}  ({len(samples)} messages, '
          f'{samples[-1][0] - t0:.2f} s span)')
    print(f'segments : {len(segs)} raw / {len(kept)} kept (min {args.min_seg}s)\n')
    print(f'{"#":>4}  {"start":>8}  {"end":>8}  {"dur":>6}  action')
    print('-' * 48)
    counts = {}
    for i, (code, s, e) in enumerate(kept, 1):
        name = _NAMES.get(code, f'UNKNOWN({code})')
        counts[name] = counts.get(name, 0) + 1
        print(f'{i:>4}  {s - t0:>8.2f}  {e - t0:>8.2f}  {e - s:>6.2f}  {code} {name}')

    print('\ncounts:', ', '.join(f'{k}={v}' for k, v in sorted(counts.items())))

    # rough motion totals from the commanded velocities
    fwd = sum(e - s for c, s, e in kept if c == 1)
    left = sum(e - s for c, s, e in kept if c == 2)
    right = sum(e - s for c, s, e in kept if c == 3)
    print(f'forward time {fwd:.2f}s   left {left:.2f}s   right {right:.2f}s')

    if args.csv:
        import csv
        with open(args.csv, 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['index', 't_start_s', 't_end_s', 'duration_s', 'action', 'name'])
            for i, (code, s, e) in enumerate(kept, 1):
                w.writerow([i, round(s - t0, 3), round(e - t0, 3), round(e - s, 3),
                            code, _NAMES.get(code, '?')])
        print(f'\ncsv -> {args.csv}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
