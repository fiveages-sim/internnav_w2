#!/usr/bin/env python3
"""Extract still frames from a rosbag2 recording of /camera_head/color/image_raw.

Useful when a VLN run missed its goal: pull the exact frames the policy saw at
given step numbers, on their own timestamps, then compare with the bridge log
(``step N/100 ... raw=[{'action': [k]}]``).

Runs in the *system* Python (needs ``rosbag2_py`` + ``cv2`` + ``numpy`` from the
ROS install), not the InternNav uv venv.

Examples
--------
# one frame every 2 s, all timestamps listed
python3 bag_frames.py ~/bags/run_20261125_145546 --every 2.0 -o /tmp/frames

# specific wall-clock offsets from bag start (seconds)
python3 bag_frames.py ~/bags/run_20261125_145546 --at 1.2 6.0 12.3 16.5 -o /tmp/frames

# contact sheet of the first N frames
python3 bag_frames.py ~/bags/run_20261125_145546 --every 1.0 --limit 24 --sheet /tmp/sheet.png
"""

import argparse
import os
import sys


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('bag', help='bag directory (contains metadata.yaml)')
    p.add_argument('--topic', default='/camera_head/color/image_raw')
    p.add_argument('--every', type=float, default=None,
                   help='save one frame every N seconds of bag time')
    p.add_argument('--at', type=float, nargs='+', default=None,
                   help='save frames nearest these offsets (seconds from bag start)')
    p.add_argument('--limit', type=int, default=0, help='max frames to save (0 = all)')
    p.add_argument('-o', '--out', default='bag_frames', help='output directory')
    p.add_argument('--sheet', default=None, help='also write a labeled contact sheet PNG here')
    p.add_argument('--cols', type=int, default=6, help='contact sheet columns')
    return p.parse_args()


def main():
    args = parse_args()

    import cv2
    import numpy as np
    import rosbag2_py
    from rclpy.serialization import deserialize_message
    from rosidl_runtime_py.utilities import get_message

    reader = rosbag2_py.SequentialReader()
    reader.open(
        rosbag2_py.StorageOptions(uri=args.bag, storage_id='mcap'),
        rosbag2_py.ConverterOptions(
            input_serialization_format='cdr', output_serialization_format='cdr'),
    )
    reader.set_filter(rosbag2_py.StorageFilter(topics=[args.topic]))

    type_map = {t.name: t.type for t in reader.get_all_topics_and_types()}
    if args.topic not in type_map:
        print(f'{args.topic} not in bag; available: {sorted(type_map)}', file=sys.stderr)
        return 1
    msg_type = get_message(type_map[args.topic])

    os.makedirs(args.out, exist_ok=True)

    # Collect (t_ns, image) for the whole topic — images are the bulk of the bag,
    # but we stream rather than load everything into RAM.
    frames = []          # list of (t_rel_s, ndarray)
    t0 = None
    last_saved = None
    wanted = list(args.at) if args.at else []

    count_seen = 0
    while reader.has_next():
        _topic, data, t_ns = reader.read_next()
        msg = deserialize_message(data, msg_type)
        count_seen += 1
        if t0 is None:
            t0 = t_ns
        t_rel = (t_ns - t0) / 1e9

        keep = False
        if wanted:
            # nearest frame to each requested offset
            for w in list(wanted):
                if t_rel >= w:
                    keep = True
                    wanted.remove(w)
        if args.every:
            if last_saved is None or t_rel - last_saved >= args.every:
                keep = True
        if keep:
            buf = np.frombuffer(bytes(msg.data), dtype=np.uint8)
            img = None
            if msg.encoding in ('rgb8', 'bgr8'):
                img = buf.reshape(msg.height, msg.width, -1)[:, :, :3]
                if msg.encoding == 'rgb8':
                    img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
                img = img.copy()
            elif msg.encoding in ('mono8', '8UC1'):
                img = cv2.cvtColor(buf.reshape(msg.height, msg.width).copy(),
                                   cv2.COLOR_GRAY2BGR)
            if img is not None:
                frames.append((t_rel, img))
                last_saved = t_rel
                if args.limit and len(frames) >= args.limit:
                    break

    if not frames:
        print(f'no frames extracted (read {count_seen} messages from {args.topic})', file=sys.stderr)
        return 1

    print(f'read {count_seen} images, saving {len(frames)}')
    for t_rel, img in frames:
        path = os.path.join(args.out, f'frame_{t_rel:08.3f}s.png')
        cv2.imwrite(path, img)
        print(f'  {path}  {img.shape[1]}x{img.shape[0]}')

    if args.sheet:
        make_sheet(frames, args.sheet, args.cols)
    return 0


def make_sheet(frames, out_path, cols):
    import cv2
    import numpy as np

    thumb_w = 320
    scaled = []
    for t_rel, img in frames:
        h, w = img.shape[:2]
        thumb_h = max(1, int(h * thumb_w / w))
        small = cv2.resize(img, (thumb_w, thumb_h))
        cv2.putText(small, f'{t_rel:.2f}s', (6, 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2, cv2.LINE_AA)
        scaled.append(small)

    rows = (len(scaled) + cols - 1) // cols
    th = max(s.shape[0] for s in scaled)
    sheet = np.zeros((rows * th, cols * thumb_w, 3), dtype=np.uint8)
    for i, s in enumerate(scaled):
        r, c = divmod(i, cols)
        sheet[r * th:r * th + s.shape[0], c * thumb_w:c * thumb_w + thumb_w] = s
    cv2.imwrite(out_path, sheet)
    print(f'contact sheet -> {out_path}  ({sheet.shape[1]}x{sheet.shape[0]})')


if __name__ == '__main__':
    sys.exit(main())
