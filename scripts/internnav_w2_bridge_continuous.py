#!/usr/bin/env python3
"""W2 ROS bridge for InternNav DualVLN **realworld** (continuous Sys1).

Talks to ``scripts/realworld/start_w2_realworld_server.py`` on zy (:8088):

  - System 2 discrete → short open-loop Twist pulses (STOP / TURN / LOOK)
  - System 1 trajectory → body-frame pure-pursuit → continuous ``/cmd_vel``

Publishes raw model I/O for rosbag / sim2real:

  /internnav/system2/discrete      Int32MultiArray
  /internnav/system2/pixel_goal    Int32MultiArray   [row, col] or empty
  /internnav/system2/debug         String JSON
  /internnav/system1/path          nav_msgs/Path     body-frame waypoints
  /internnav/system1/debug         String JSON
  /internnav/observation           Image             frame sent to model
  /internnav/step                  String JSON       unified step log
  /cmd_vel                         Twist

Does **not** use the VLN-CE / Habitat discrete AgentClient path.

Preprocessing (senior / DualVLN training match):

  Orbbec RGB/depth arrive as 1280×720 (16:9). Direct stretch to 640×480
  breaks aspect and is OOD. Instead:

    1280×720  --center-crop-->  960×720 (4:3)  --(optional resize)-->  model

  Default is crop-only (no stretch). The realworld agent then resizes the
  4:3 frame to its ``--resize_w/h`` (typically 384×384). The same crop is
  applied to depth. Server intrinsics must use the cropped frame
  (cx reduced by the left crop offset).

On W2-019 (system Python 3.12 + ROS Jazzy):

  python3 ~/internnav_w2_bridge_continuous.py \\
    --host 192.168.110.35 --port 8088 \\
    --rgb-topic /camera_head/color/image_raw \\
    --depth-topic /camera_head/depth/image_raw \\
    --no-use-sim-time --dry-run \\
    --instruction "Find and move towards the black chair and stop in front of it."
"""

from __future__ import annotations

import argparse
import io
import json
import math
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import rclpy
import requests
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry, Path
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import Image
from std_msgs.msg import Int32MultiArray, MultiArrayDimension, String

_ACTION_NAMES = {
    0: "STOP",
    1: "FORWARD",
    2: "TURN_LEFT",
    3: "TURN_RIGHT",
    -1: "WAIT/LOOK_DOWN",
    5: "LOOK_DOWN",
}


def _qos() -> QoSProfile:
    return QoSProfile(
        reliability=ReliabilityPolicy.RELIABLE,
        durability=DurabilityPolicy.VOLATILE,
        history=HistoryPolicy.KEEP_LAST,
        depth=5,
    )


def imgmsg_to_rgb(msg: Image) -> np.ndarray:
    enc = (msg.encoding or "").lower()
    if enc not in ("rgb8", "bgr8", "rgba8", "bgra8"):
        raise ValueError(f"Unsupported encoding {msg.encoding!r}")
    channels = 4 if enc.endswith("a8") else 3
    row_bytes = msg.width * channels
    buf = np.frombuffer(msg.data, dtype=np.uint8)
    if msg.step == row_bytes:
        img = buf.reshape(msg.height, msg.width, channels)
    else:
        img = buf.reshape(msg.height, msg.step)[:, :row_bytes].reshape(
            msg.height, msg.width, channels
        )
    if channels == 4:
        img = img[:, :, :3]
        enc = "rgb8" if enc.startswith("rgb") else "bgr8"
    if enc == "bgr8":
        img = img[:, :, ::-1]
    return np.ascontiguousarray(img)


def imgmsg_to_depth_m(msg: Image) -> np.ndarray:
    """Return float32 depth in metres."""
    enc = (msg.encoding or "").lower()
    h, w = msg.height, msg.width
    if enc in ("16uc1", "mono16"):
        buf = np.frombuffer(msg.data, dtype=np.uint16)
        step = msg.step // 2
        depth = buf.reshape(h, step)[:, :w].astype(np.float32) / 1000.0
    elif enc in ("32fc1",):
        buf = np.frombuffer(msg.data, dtype=np.float32)
        step = msg.step // 4
        depth = buf.reshape(h, step)[:, :w].copy()
    else:
        raise ValueError(f"Unsupported depth encoding {msg.encoding!r}")
    depth[~np.isfinite(depth)] = 0.0
    depth[depth < 0] = 0.0
    return depth


def center_crop_to_aspect(
    img: np.ndarray, aspect_wh: float = 4.0 / 3.0
) -> Tuple[np.ndarray, int, int]:
    """Center-crop so width/height == ``aspect_wh``.

    For W2 Orbbec 1280×720 (16:9) → 960×720 (4:3) with ``x0=160``.
    Returns ``(cropped, x0, y0)``.
    """
    h, w = img.shape[:2]
    if h <= 0 or w <= 0:
        raise ValueError(f"bad image shape {img.shape}")
    cur = w / float(h)
    if abs(cur - aspect_wh) < 1e-3:
        return np.ascontiguousarray(img), 0, 0
    if cur > aspect_wh:
        new_w = int(round(h * aspect_wh))
        new_w = max(1, min(new_w, w))
        x0 = (w - new_w) // 2
        return np.ascontiguousarray(img[:, x0 : x0 + new_w]), x0, 0
    new_h = int(round(w / aspect_wh))
    new_h = max(1, min(new_h, h))
    y0 = (h - new_h) // 2
    return np.ascontiguousarray(img[y0 : y0 + new_h, :]), 0, y0


def maybe_resize(
    img: np.ndarray, width: int, height: int, *, nearest: bool = False
) -> np.ndarray:
    """Resize only when width/height are positive and differ from ``img``."""
    if width <= 0 or height <= 0:
        return img
    if img.shape[1] == width and img.shape[0] == height:
        return img
    import cv2

    interp = cv2.INTER_NEAREST if nearest else cv2.INTER_AREA
    return cv2.resize(img, (width, height), interpolation=interp)


def rgb_to_jpeg_bytes(rgb: np.ndarray) -> bytes:
    try:
        from PIL import Image as PILImage

        bio = io.BytesIO()
        PILImage.fromarray(rgb).save(bio, format="JPEG", quality=90)
        return bio.getvalue()
    except ImportError:
        import cv2

        ok, buf = cv2.imencode(".jpg", rgb[:, :, ::-1], [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        if not ok:
            raise RuntimeError("cv2.imencode JPEG failed")
        return buf.tobytes()


def depth_m_to_png_bytes(depth_m: np.ndarray) -> bytes:
    """Official realworld protocol: uint16 PNG with metres * 10000."""
    depth_u16 = np.clip(depth_m * 10000.0, 0, 65535).astype(np.uint16)
    try:
        from PIL import Image as PILImage

        bio = io.BytesIO()
        PILImage.fromarray(depth_u16).save(bio, format="PNG")
        return bio.getvalue()
    except ImportError:
        import cv2

        ok, buf = cv2.imencode(".png", depth_u16)
        if not ok:
            raise RuntimeError("cv2.imencode PNG failed")
        return buf.tobytes()


def yaw_from_quat(q) -> float:
    # z,w dominant for planar yaw
    return math.atan2(2.0 * q.z * q.w, 1.0 - 2.0 * q.z * q.z)


def pure_pursuit_vw(
    traj_xy: np.ndarray,
    lookahead_m: float = 0.35,
    v_nom: float = 0.15,
    w_max: float = 0.25,
    goal_tol: float = 0.12,
) -> Tuple[float, float, bool]:
    """Body-frame trajectory [[x,y], ...] → (v, w, done)."""
    if traj_xy is None or len(traj_xy) < 2:
        return 0.0, 0.0, True
    pts = np.asarray(traj_xy, dtype=np.float64)[:, :2]
    goal = pts[-1]
    if float(np.linalg.norm(goal)) < goal_tol:
        return 0.0, 0.0, True

    # cumulative arc length; pick lookahead
    diffs = np.diff(pts, axis=0)
    seglen = np.linalg.norm(diffs, axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seglen)])
    target_s = min(lookahead_m, float(cum[-1]))
    idx = int(np.searchsorted(cum, target_s, side="left"))
    idx = min(max(idx, 1), len(pts) - 1)
    target = pts[idx]

    bearing = math.atan2(float(target[1]), float(target[0]))
    dist = float(np.linalg.norm(target))
    v = float(np.clip(v_nom * max(0.0, math.cos(bearing)), 0.0, v_nom))
    # slow when turning hard
    if abs(bearing) > math.radians(45):
        v *= 0.35
    w = float(np.clip(1.8 * bearing, -w_max, w_max))
    if dist < 0.05 and float(np.linalg.norm(goal)) < goal_tol * 2:
        return 0.0, 0.0, True
    return v, w, False


class RealworldHttpClient:
    def __init__(self, host: str, port: int, url_path: str = "/eval_dual"):
        self.url = f"http://{host}:{port}{url_path}"
        self._reset_next = True

    def health(self) -> Dict[str, Any]:
        r = requests.get(self.url.rsplit("/", 1)[0] + "/health", timeout=5)
        r.raise_for_status()
        return r.json()

    def step(
        self,
        rgb: np.ndarray,
        depth_m: np.ndarray,
        instruction: str,
    ) -> Dict[str, Any]:
        payload = {
            "reset": self._reset_next,
            "instruction": instruction,
        }
        self._reset_next = False
        files = {
            "image": ("rgb.jpg", rgb_to_jpeg_bytes(rgb), "image/jpeg"),
            "depth": ("depth.png", depth_m_to_png_bytes(depth_m), "image/png"),
        }
        r = requests.post(
            self.url,
            files=files,
            data={"json": json.dumps(payload)},
            timeout=600,
        )
        r.raise_for_status()
        return r.json()

    def request_reset(self) -> None:
        self._reset_next = True


class W2ContinuousBridge(Node):
    def __init__(self, opts: argparse.Namespace) -> None:
        super().__init__("internnav_w2_bridge_continuous")
        self.set_parameters(
            [Parameter("use_sim_time", Parameter.Type.BOOL, opts.use_sim_time)]
        )
        self.opts = opts
        self._lock = threading.Lock()
        self._latest_rgb: Optional[np.ndarray] = None
        self._latest_rgb_msg: Optional[Image] = None
        self._latest_depth: Optional[np.ndarray] = None
        self._odom_xyyaw: Optional[Tuple[float, float, float]] = None
        self._frames = 0
        self._step_index = 0

        self._cmd_pub = self.create_publisher(Twist, "/cmd_vel", 10)
        self._obs_pub = self.create_publisher(Image, "/internnav/observation", 10)
        self._step_pub = self.create_publisher(String, "/internnav/step", 10)
        self._s2_disc_pub = self.create_publisher(
            Int32MultiArray, "/internnav/system2/discrete", 10
        )
        self._s2_pix_pub = self.create_publisher(
            Int32MultiArray, "/internnav/system2/pixel_goal", 10
        )
        self._s2_dbg_pub = self.create_publisher(String, "/internnav/system2/debug", 10)
        self._s1_path_pub = self.create_publisher(Path, "/internnav/system1/path", 10)
        self._s1_dbg_pub = self.create_publisher(String, "/internnav/system1/debug", 10)

        self.create_subscription(Image, opts.rgb_topic, self._on_rgb, _qos())
        if opts.depth_topic:
            self.create_subscription(Image, opts.depth_topic, self._on_depth, _qos())
        self.create_subscription(
            Odometry, opts.odom_topic, self._on_odom, _qos()
        )

        self._preprocess_meta: Dict[str, Any] = {}
        resize_s = (
            f"{opts.width}x{opts.height}"
            if opts.width > 0 and opts.height > 0
            else "keep"
        )
        self.get_logger().info(
            f"Continuous bridge: instruction={opts.instruction!r} "
            f"rgb={opts.rgb_topic} depth={opts.depth_topic or 'DUMMY'} "
            f"crop_aspect={opts.crop_aspect if not opts.no_crop else 'OFF'} "
            f"resize={resize_s} "
            f"server={opts.host}:{opts.port} dry_run={opts.dry_run}"
        )

    def _preprocess_rgb(self, rgb: np.ndarray) -> Tuple[np.ndarray, Dict[str, Any]]:
        meta: Dict[str, Any] = {
            "src_hw": [int(rgb.shape[0]), int(rgb.shape[1])],
            "crop": False,
            "crop_xy": [0, 0],
            "crop_hw": None,
            "resize_wh": None,
        }
        if not self.opts.no_crop:
            rgb, x0, y0 = center_crop_to_aspect(rgb, self.opts.crop_aspect)
            meta["crop"] = True
            meta["crop_xy"] = [int(x0), int(y0)]
            meta["crop_hw"] = [int(rgb.shape[0]), int(rgb.shape[1])]
        rgb = maybe_resize(rgb, self.opts.width, self.opts.height, nearest=False)
        if self.opts.width > 0 and self.opts.height > 0:
            meta["resize_wh"] = [int(self.opts.width), int(self.opts.height)]
        meta["out_hw"] = [int(rgb.shape[0]), int(rgb.shape[1])]
        return rgb, meta

    def _preprocess_depth(self, depth: np.ndarray) -> np.ndarray:
        if not self.opts.no_crop:
            depth, _, _ = center_crop_to_aspect(depth, self.opts.crop_aspect)
        return maybe_resize(depth, self.opts.width, self.opts.height, nearest=True)

    def _on_rgb(self, msg: Image) -> None:
        try:
            rgb = imgmsg_to_rgb(msg)
        except ValueError as exc:
            self.get_logger().warn(str(exc))
            return
        rgb, meta = self._preprocess_rgb(rgb)
        out = Image()
        out.header = msg.header
        out.height, out.width = int(rgb.shape[0]), int(rgb.shape[1])
        out.encoding = "rgb8"
        out.is_bigendian = 0
        out.step = out.width * 3
        out.data = np.ascontiguousarray(rgb).tobytes()
        with self._lock:
            self._latest_rgb = rgb
            self._latest_rgb_msg = out
            self._preprocess_meta = meta
            self._frames += 1

    def _on_depth(self, msg: Image) -> None:
        try:
            depth = imgmsg_to_depth_m(msg)
        except ValueError as exc:
            self.get_logger().warn(str(exc))
            return
        depth = self._preprocess_depth(depth)
        with self._lock:
            self._latest_depth = depth

    def _on_odom(self, msg: Odometry) -> None:
        p = msg.pose.pose.position
        yaw = yaw_from_quat(msg.pose.pose.orientation)
        with self._lock:
            self._odom_xyyaw = (float(p.x), float(p.y), float(yaw))

    def wait_for_rgb(self, timeout_s: float = 30.0) -> np.ndarray:
        t0 = time.time()
        while time.time() - t0 < timeout_s:
            with self._lock:
                if self._latest_rgb is not None:
                    return self._latest_rgb.copy()
            time.sleep(0.05)
        raise TimeoutError(f"Timed out waiting for {self.opts.rgb_topic}")

    def current_rgb_depth(self) -> Tuple[np.ndarray, np.ndarray, Image, Dict[str, Any]]:
        with self._lock:
            if self._latest_rgb is None or self._latest_rgb_msg is None:
                raise RuntimeError("no rgb")
            rgb = self._latest_rgb.copy()
            msg = self._latest_rgb_msg
            meta = dict(self._preprocess_meta)
            if self._latest_depth is not None:
                depth = self._latest_depth.copy()
            else:
                depth = np.full(
                    (rgb.shape[0], rgb.shape[1]),
                    self.opts.dummy_depth_m,
                    dtype=np.float32,
                )
            # Keep depth spatially aligned with RGB after crop/resize.
            if depth.shape[:2] != rgb.shape[:2]:
                import cv2

                depth = cv2.resize(
                    depth,
                    (rgb.shape[1], rgb.shape[0]),
                    interpolation=cv2.INTER_NEAREST,
                )
        return rgb, depth, msg, meta

    def stop(self) -> None:
        if not self.opts.dry_run:
            self._cmd_pub.publish(Twist())

    def publish_cmd(self, v: float, w: float) -> None:
        if self.opts.dry_run:
            return
        tw = Twist()
        tw.linear.x = float(v)
        tw.angular.z = float(w)
        self._cmd_pub.publish(tw)

    def _pub_int_array(self, pub, values: List[int]) -> None:
        msg = Int32MultiArray()
        msg.layout.dim = [
            MultiArrayDimension(label="data", size=len(values), stride=len(values))
        ]
        msg.data = [int(v) for v in values]
        pub.publish(msg)

    def publish_system2(
        self,
        discrete: Optional[List[int]],
        pixel_goal: Optional[List[int]],
        debug: Dict[str, Any],
    ) -> None:
        if discrete is not None:
            self._pub_int_array(self._s2_disc_pub, discrete)
        else:
            self._pub_int_array(self._s2_disc_pub, [])
        if pixel_goal is not None:
            self._pub_int_array(self._s2_pix_pub, pixel_goal)
        else:
            self._pub_int_array(self._s2_pix_pub, [])
        s = String()
        s.data = json.dumps(debug, default=str)
        self._s2_dbg_pub.publish(s)

    def publish_system1(self, traj: Optional[np.ndarray], debug: Dict[str, Any]) -> None:
        path = Path()
        path.header.stamp = self.get_clock().now().to_msg()
        path.header.frame_id = "base_footprint"
        if traj is not None:
            pts = np.asarray(traj, dtype=np.float64)
            for p in pts:
                ps = PoseStamped()
                ps.header = path.header
                ps.pose.position.x = float(p[0])
                ps.pose.position.y = float(p[1]) if p.shape[0] > 1 else 0.0
                ps.pose.orientation.w = 1.0
                path.poses.append(ps)
        self._s1_path_pub.publish(path)
        s = String()
        s.data = json.dumps(debug, default=str)
        self._s1_dbg_pub.publish(s)

    def publish_step(self, payload: Dict[str, Any]) -> None:
        s = String()
        s.data = json.dumps(payload, default=str)
        self._step_pub.publish(s)

    def execute_discrete(self, actions: List[int]) -> None:
        """Open-loop pulses for Sys2 view adjust / STOP (same primitives as discrete bridge)."""
        for a in actions:
            name = _ACTION_NAMES.get(a, f"UNKNOWN({a})")
            self.get_logger().info(f"Sys2 discrete action={a} ({name})")
            if a in (0, -1, 5):
                self.stop()
                time.sleep(0.15)
                continue
            if self.opts.dry_run:
                time.sleep(0.2)
                continue
            twist = Twist()
            duration = 0.4
            if a == 1:
                twist.linear.x = self.opts.lin_x
                duration = abs(self.opts.forward_m / max(self.opts.lin_x, 1e-3))
            elif a == 2:
                twist.angular.z = abs(self.opts.yaw_rate)
                duration = abs(math.radians(self.opts.turn_deg) / max(self.opts.yaw_rate, 1e-3))
            elif a == 3:
                twist.angular.z = -abs(self.opts.yaw_rate)
                duration = abs(math.radians(self.opts.turn_deg) / max(self.opts.yaw_rate, 1e-3))
            else:
                self.get_logger().warn(f"Unmapped discrete {a}; stop")
                self.stop()
                continue
            duration = float(np.clip(duration, 0.2, 3.0))
            t_end = time.time() + duration
            while time.time() < t_end and rclpy.ok():
                self._cmd_pub.publish(twist)
                time.sleep(0.05)
            self.stop()

    def track_trajectory(self, traj: np.ndarray, track_s: float) -> Dict[str, Any]:
        """Pure-pursuit track of body-frame traj for ``track_s`` seconds."""
        t0 = time.time()
        samples = 0
        last_vw = (0.0, 0.0)
        done = False
        rate_dt = 1.0 / max(self.opts.control_hz, 1.0)
        while time.time() - t0 < track_s and rclpy.ok() and not done:
            v, w, done = pure_pursuit_vw(
                traj,
                lookahead_m=self.opts.lookahead_m,
                v_nom=self.opts.lin_x,
                w_max=self.opts.yaw_rate,
                goal_tol=self.opts.goal_tol,
            )
            last_vw = (v, w)
            self.publish_cmd(v, w)
            samples += 1
            time.sleep(rate_dt)
        self.stop()
        return {
            "track_s": round(time.time() - t0, 3),
            "samples": samples,
            "last_v": last_vw[0],
            "last_w": last_vw[1],
            "reached": done,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instruction", required=True)
    parser.add_argument("--host", default="192.168.110.35")
    parser.add_argument("--port", type=int, default=8088)
    parser.add_argument("--rgb-topic", default="/camera_head/color/image_raw")
    parser.add_argument(
        "--depth-topic",
        default="",
        help="Optional aligned depth topic. Empty → constant dummy depth.",
    )
    parser.add_argument("--odom-topic", default="/chassis/v1/odometry")
    parser.add_argument(
        "--crop-aspect",
        type=float,
        default=4.0 / 3.0,
        help="Center-crop RGB/depth to this width/height ratio before any resize "
        "(default 4/3: 1280x720 → 960x720). Use --no-crop to disable.",
    )
    parser.add_argument(
        "--no-crop",
        action="store_true",
        help="Disable aspect crop (legacy / debug only — stretches OOD).",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=0,
        help="Optional width AFTER crop. 0 = keep cropped size (recommended).",
    )
    parser.add_argument(
        "--height",
        type=int,
        default=0,
        help="Optional height AFTER crop. 0 = keep cropped size (recommended).",
    )
    parser.add_argument("--dummy-depth-m", type=float, default=1.5)
    parser.add_argument("--lin-x", type=float, default=0.15)
    parser.add_argument("--yaw-rate", type=float, default=0.25)
    parser.add_argument("--forward-m", type=float, default=0.25)
    parser.add_argument("--turn-deg", type=float, default=12.0)
    parser.add_argument("--lookahead-m", type=float, default=0.35)
    parser.add_argument("--goal-tol", type=float, default=0.12)
    parser.add_argument("--control-hz", type=float, default=20.0)
    parser.add_argument(
        "--track-s",
        type=float,
        default=1.2,
        help="Seconds to track Sys1 traj before next HTTP step.",
    )
    parser.add_argument("--max-steps", type=int, default=80)
    parser.add_argument("--step-pause", type=float, default=0.05)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--use-sim-time", action=argparse.BooleanOptionalAction, default=False)
    opts = parser.parse_args()
    if not opts.depth_topic:
        opts.depth_topic = ""
    if (opts.width > 0) != (opts.height > 0):
        parser.error("--width and --height must both be >0 (resize after crop) or both 0 (keep)")
    if opts.width > 0 and opts.height > 0:
        aspect = opts.width / float(opts.height)
        if abs(aspect - opts.crop_aspect) > 0.05 and not opts.no_crop:
            print(
                f"[warn] post-crop resize {opts.width}x{opts.height} aspect "
                f"{aspect:.3f} != crop-aspect {opts.crop_aspect:.3f} — "
                "this re-introduces stretch OOD; prefer --width 0 --height 0",
                flush=True,
            )

    # Ctrl+C must reach our finally block while the context is alive, or the
    # final zero Twist is dropped ("zenoh session is closed").
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = W2ContinuousBridge(opts)
    executor = SingleThreadedExecutor()
    executor.add_node(node)
    spin_thread = threading.Thread(target=executor.spin, daemon=True)
    spin_thread.start()

    client = RealworldHttpClient(opts.host, opts.port)
    try:
        node.get_logger().info(f"Waiting for {opts.rgb_topic} …")
        node.wait_for_rgb()
        try:
            h = client.health()
            node.get_logger().info(f"Server health: {h}")
        except Exception as exc:
            node.get_logger().warn(f"Health check failed ({exc}); continuing to /eval_dual")

        node.get_logger().info(
            f"Connecting to realworld HTTP {opts.host}:{opts.port} "
            "(internvla_n1_agent_realworld — continuous Sys1)."
        )
        client.request_reset()

        for step in range(1, opts.max_steps + 1):
            if not rclpy.ok():
                break
            rgb, depth, obs_msg, prep_meta = node.current_rgb_depth()
            try:
                node._obs_pub.publish(obs_msg)
            except Exception:
                pass

            t0 = time.time()
            try:
                resp = client.step(rgb, depth, opts.instruction)
            except Exception as exc:
                node.get_logger().error(f"HTTP step failed: {exc}")
                node.stop()
                break
            infer_s = time.time() - t0

            branch = resp.get("branch") or (
                "system2_discrete"
                if "discrete_action" in resp
                else "system1_trajectory"
                if "trajectory" in resp
                else "unknown"
            )
            discrete = resp.get("discrete_action")
            traj = resp.get("trajectory")
            pixel = resp.get("pixel_goal")
            s2 = resp.get("system2") or {}
            s1 = resp.get("system1") or {}
            if pixel is None:
                pixel = s2.get("pixel_goal")
            if discrete is None and s2.get("discrete_action") is not None:
                discrete = s2["discrete_action"]
            if traj is None and s1.get("trajectory") is not None:
                traj = s1["trajectory"]

            node.publish_system2(
                discrete if discrete is not None else None,
                pixel if pixel is not None else None,
                {
                    "step": step,
                    "branch": branch,
                    "discrete_action": discrete,
                    "pixel_goal": pixel,
                    "infer_s": round(infer_s, 4),
                    "server_infer_s": resp.get("infer_s"),
                    "look_down": resp.get("look_down"),
                    "preprocess": prep_meta,
                },
            )

            traj_arr = None
            track_info: Dict[str, Any] = {}
            if traj is not None:
                traj_arr = np.asarray(traj, dtype=np.float64)
                node.publish_system1(
                    traj_arr,
                    {
                        "step": step,
                        "n_points": int(traj_arr.shape[0]),
                        "end_xy": traj_arr[-1, :2].tolist() if traj_arr.size else None,
                        "infer_s": round(infer_s, 4),
                    },
                )
            else:
                node.publish_system1(None, {"step": step, "trajectory": None})

            node.get_logger().info(
                f"step {step}/{opts.max_steps}  infer={infer_s:.1f}s  branch={branch}  "
                f"discrete={discrete}  pixel={pixel}  "
                f"traj_pts={0 if traj_arr is None else len(traj_arr)}  "
                f"img={rgb.shape[1]}x{rgb.shape[0]}"
            )

            stopped = False
            if discrete is not None:
                if any(int(a) == 0 for a in discrete):
                    node.execute_discrete(discrete)
                    stopped = True
                else:
                    node.execute_discrete(discrete)
            elif traj_arr is not None:
                track_info = node.track_trajectory(traj_arr, opts.track_s)
            else:
                node.stop()
                time.sleep(0.2)

            node.publish_step(
                {
                    "step": step,
                    "instruction": opts.instruction,
                    "branch": branch,
                    "infer_s": round(infer_s, 4),
                    "discrete_action": discrete,
                    "pixel_goal": pixel,
                    "trajectory": None if traj_arr is None else traj_arr.tolist(),
                    "track": track_info,
                    "dummy_depth": not bool(opts.depth_topic),
                    "preprocess": prep_meta,
                    "rgb_hw": [int(rgb.shape[0]), int(rgb.shape[1])],
                    "t": round(time.time(), 3),
                }
            )

            if stopped:
                node.get_logger().info("Sys2/policy returned STOP — ending loop.")
                break

            time.sleep(opts.step_pause)

    except KeyboardInterrupt:
        node.get_logger().info("Interrupted.")
    finally:
        for _ in range(3):
            try:
                node.stop()
            except Exception:
                pass
            time.sleep(0.05)
        try:
            executor.shutdown(timeout_sec=1.0)
        except Exception:
            pass
        spin_thread.join(timeout=2.0)
        try:
            node.destroy_node()
        except Exception:
            pass
        try:
            if rclpy.ok():
                rclpy.shutdown()
        except Exception:
            pass


if __name__ == "__main__":
    main()
