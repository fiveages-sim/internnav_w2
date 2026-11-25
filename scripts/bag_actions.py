#!/usr/bin/env python3
"""Reconstruct the InternNav action timeline from a rosbag2 recording.

The bridge does **not** publish action labels — it publishes the mapped
``geometry_msgs/Twist`` on ``/cmd_vel`` (see ``internnav_w2_bridge.py``,
``execute_action``). Each discrete action becomes a burst of Twists for a fixed
duration, then a single zero Twist. So the action sequence is recoverable:

    (0.00, -0.25)  -> 3  TURN_RIGHT
    (0.00, +0.25)  -> 2  TURN_LEFT
    (0.15,  0.00)  -> 1  FORWARD
    (0.00,  0.00)  -> 0  STOP / WAIT   (also -1, 5)

Outputs a table of ``t_rel  action  name  duration`` plus optional CSV, and can
mark which frames to extract for each action.

Runs in the *system* Python with ROS sourcing (needs ``rosbag2_py``).

Examples
--------
python3 bag_actions.py ~/bags/run_20261125_145546
python3 bag_actions.py ~/bags/run_20261125_145546 --csv /tmp/actions.csv
python3 bag_actions.py ~/bags/run_20261125_145546 --frames /tmp/action_frames
"""

import argparse
import csv
import os
import sys


def parse_args():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('bag', help='bag directory (contains metadata.yaml)')
    p.add_argument('--cmd-topic', default='/cmd_vel')
    p.add_argument('--img-topic', default='/camera_head/color/image_raw')
    p.add_argument('--lin-x', type=float, default=None,
                   help='FORWARD linear.x the bridge used (auto-detected if omitted)')
    p.add_argument('--yaw-rate', type=float, default=None,
                   help='turn angular.z the bridge used (auto-detected if omitted)')
    p.add_argument('--min-burst', type=float, default=0.2,
                   help='min seconds to count as a motion burst (drops the 1-sample zero)')
    p.add_argument('--csv', default=None, help='write the timeline as CSV')
    p.add_argument('--frames', default=None,
                   help='also save one camera frame per action into this directory')
    p.add_argument('--tol', type=float, default=0.02,
                   help='float comparison tolerance for Twist matching')
    return p.parse_args()


def main():
    args = parse_args()

    import rosbag2_py
    from rclpy.serialization import deserialize_message
    from rosidl_runtime_py.utilities import get_message

    reader = rosbag2_py.SequentialReader()
    reader.open(
        rosbag2_py.StorageOptions(uri=args.bag, storage_id='mcap'),
        rosbag2_py.ConverterOptions(input_serialization_format='cdr',
                                    output_serialization_format='cdr'),
    )
    types = {t.name: t.type for t in reader.get_all_topics_and_types()}
    if args.cmd_topic not in types:
        print(f'{args.cmd_topic} not in bag; have {sorted(types)}', file=sys.stderr)
        return 1

    msg_type = get_message(types[args.cmd_topic])
    reader.set_filter(rosbag2_py.StorageFilter(topics=[args.cmd_topic]))
    samples = []                       # (t_ns, lin_x, ang_z)
    while reader.has_next():
        _topic, data, t_ns = reader.read_next()
        m = deserialize_message(data, msg_type)
        samples.append((t_ns, float(m.linear.x), float(m.angular.z)))

    if not samples:
        print('no /cmd_vel messages in bag', file=sys.stderr)
        return 1

    t0 = samples[0][0]

    # Auto-detect the magnitudes the bridge used (largest non-zero values).
    lin_mag = args.lin_x or max((abs(lx) for _, lx, _ in samples), default=0.0)
    yaw_mag = args.yaw_rate or max((abs(az) for _, _, az in samples), default=0.0)

    def classify(lx, az):
        tol = args.tol
        if abs(lx) < tol and abs(az) < tol:
            return 0, 'STOP/WAIT'
        if abs(az) < tol and lx > 0:
            return 1, 'FORWARD'
        if abs(lx) < tol and az > 0:
            return 2, 'TURN_LEFT'
        if abs(lx) < tol and az < 0:
            return 3, 'TURN_RIGHT'
        return -99, f'MIXED(lx={lx:.2f},az={az:.2f})'

    # Collapse consecutive identical samples into runs.
    runs = []
    for t_ns, lx, az in samples:
        a, name = classify(lx, az)
        if runs and runs[-1]['action'] == a:
            runs[-1]['end'] = t_ns
            runs[-1]['n'] += 1
        else:
            runs.append({'action': a, 'name': name, 'start': t_ns,
                         'end': t_ns, 'n': 1})

    # Drop sub-threshold runs (the single zero Twist between actions).
    actions = [r for r in runs
               if r['action'] in (1, 2, 3)
               and (r['end'] - r['start']) / 1e9 >= args.min_burst]

    print(f'bag       : {args.bag}')
    print(f'cmd_vel   : {len(samples)} messages, {len(runs)} raw runs')
    print(f'detected  : FORWARD lin.x={lin_mag:g}, turn ang.z={yaw_mag:g}')
    print(f'actions   : {len(actions)} motion bursts '
          f'(each ~{(actions[0]["end"] - actions[0]["start"]) / 1e9:.2f}s)')
    print()
    print(f'{"step":>4}  {"t_start":>9}  {"dur":>6}  {"code":>4}  name')
    print('-' * 46)

    rows = []
    for i, r in enumerate(actions, 1):
        t_start = (r['start'] - t0) / 1e9
        dur = (r['end'] - r['start']) / 1e9
        print(f'{i:>4}  {t_start:>8.3f}s  {dur:>5.2f}s  {r["action"]:>4}  {r["name"]}')
        rows.append({'step': i, 't_start_s': round(t_start, 4),
                     'duration_s': round(dur, 3), 'action': r['action'],
                     'name': r['name']})

    # Same-action streak summary — the signature of "spinning in place".
    print()
    streaks = []
    for r in actions:
        if streaks and streaks[-1][0] == r['name']:
            streaks[-1][1] += 1
        else:
            streaks.append([r['name'], 1])
    print('streaks:', ', '.join(f'{n}x {name}' for name, n in streaks))

    if args.csv:
        with open(args.csv, 'w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=['step', 't_start_s', 'duration_s',
                                               'action', 'name'])
            w.writeheader()
            w.writerows(rows)
        print(f'CSV -> {args.csv}')

    if args.frames:
        save_action_frames(args, actions, t0, lin_mag, yaw_mag)
    return 0


def save_action_frames(args, actions, t0, lin_mag, yaw_mag):
    """Grab the camera frame at the *start* of each action (what the policy saw)."""
    import cv2
    import numpy as np
    import rosbag2_py
    from rclpy.serialization import deserialize_message
    from rosidl_runtime_py.utilities import get_message

    reader = rosbag2_py.SequentialReader()
    reader.open(
        rosbag2_py.StorageOptions(uri=args.bag, storage_id='mcap'),
        rosbag2_py.ConverterOptions(input_serialization_format='cdr',
                                    output_serialization_format='cdr'),
    )
    types = {t.name: t.type for t in reader.get_all_topics_and_types()}
    if args.img_topic not in types:
        print(f'{args.img_topic} not in bag; skipping frames', file=sys.stderr)
        return
    msg_type = get_message(types[args.img_topic])
    reader.set_filter(rosbag2_py.StorageFilter(topics=[args.img_topic]))

    os.makedirs(args.frames, exist_ok=True)
    targets = [(i, (r['start'] - t0) / 1e9, r['name'])
               for i, r in enumerate(actions, 1)]
    pending = list(targets)
    saved = 0
    prev = None

    while reader.has_next() and pending:
        _topic, data, t_ns = reader.read_next()
        t_rel = (t_ns - t0) / 1e9
        if prev is not None:
            while pending and pending[0][1] <= t_rel:
                step, want, name = pending.pop(0)
                msg = deserialize_message(data, msg_type)
                buf = np.frombuffer(bytes(msg.data), dtype=np.uint8)
                img = buf.reshape(msg.height, msg.width, -1)[:, :, :3]
                if msg.encoding == 'rgb8':
                    img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
                path = os.path.join(args.frames, f'step{step:03d}_{name}.png')
                cv2.imwrite(path, img.copy())
                saved += 1
        prev = t_ns

    print(f'frames -> {args.frames} ({saved} images)')


if __name__ == '__main__':
    sys.exit(main())
