# W2 navigation deployment — reference

## Rosbag topic list

```bash
ros2 bag record -o ~/bags/socialgen_hi_cont_$(date +%Y%m%d_%H%M%S) \
  --max-bag-size 3000000000 --max-bag-duration 180 \
  --topics \
  /camera_head/color/image_raw /internnav/observation /internnav/step \
  /internnav/system2/discrete /internnav/system2/pixel_goal /internnav/system2/debug \
  /internnav/system1/path /internnav/system1/debug \
  /cmd_vel /chassis/v1/odometry
```

- Size/duration flags only split files (a long run can produce `_0.mcap` and `_1.mcap`).
- Never use `-a`; it pulls LiDAR/TF and multiplies size.
- `--max-bag-size3000000000` (missing space) is a typo that silently changes parsing. Check the pasted command.
- Depth (`/camera_head/depth/image_raw`) is used by the bridge but not recorded by default.
- Typical size: 1–3 GB per minute-scale run, ~50% after gzip.

## Bridge internals (`scripts/internnav_w2_bridge_continuous.py`)

- Centre-crops 1280×720 head RGB/depth to 4:3 → 960×720 (`--crop-aspect`), JPEG/PNG over HTTP.
- Each loop: send frame + instruction → server returns either
  - `system1_trajectory`: 33 body-frame waypoints → pure pursuit at `--control-hz` (20 Hz) for `--track-s` seconds, capped by `--lin-x`/`--yaw-rate`;
  - `system2_discrete`: actions `0 STOP, 1 FORWARD, 2 LEFT, 3 RIGHT, 5/-1 LOOK_DOWN/WAIT` executed as open-loop pulses (`--turn-deg 12`, `--forward-m 0.25`).
- Any `0` in a discrete list ends the run (`Sys2/policy returned STOP — ending loop`).
- Publishes `/internnav/*` debug topics so bags can be analysed offline (`scripts/bag_actions.py`, `scripts/bag_frames.py`).

## Server internals

- `scripts/realworld/start_w2_realworld_server.py` wraps `InternVLAN1AsyncAgent` (`internnav/agent/internvla_n1_agent_realworld.py`).
- System 2 (Qwen2.5-VL, ~2.5–3.5 s) re-plans every `--plan_step_gap` steps (default 4; visible as a `pixel=[r,c]` every ~6 bridge steps). It outputs a pixel goal + latent, or discrete actions/STOP.
- System 1 (NextDiT diffusion head, ~0.3–0.8 s) turns the latent + current RGB/depth into a trajectory on the other steps.
- System prompt template: "You are an autonomous navigation assistant. Your task is to <instruction>. … output STOP when you have successfully completed the task."

## Why motion is stop-and-go

`--track-s` is how long the robot follows each trajectory. It does not cause STOP. After each window the bridge publishes a zero Twist and blocks on the next HTTP call. So the robot drives 1.2 s, then pauses for inference (longer on System 2 steps). Raising `--track-s` lengthens bursts but stales the trajectory.

To get continuous motion, change the bridge to run inference concurrently. Keep tracking the last trajectory (or hold last v/w) while the next request is in flight, and swap trajectories on arrival. Remove the unconditional `self.stop()` at the end of `track_trajectory()`, keep a staleness timeout, and keep STOP/safety precedence.

## LiDAR status (chassis)

- Chassis `lidar` unit runs two Livox MID-360 (`livox_ros_driver2`, `multi_topic:=1`, `xfer_format:=0`).
- Topics (chassis-internal only): `/driver/lidar/lidar_front/point_cloud/Data`, `/driver/lidar/lidar_back/point_cloud/Data`; `sensor_msgs/PointCloud2`, RELIABLE/VOLATILE/KEEP_LAST(64), 10 Hz.
- **Not exported to domain 77** (needs 小龙 via `domain_edge`). **No TF to `base_footprint`**; both use `livox_frame`. Publish measured static TFs with distinct child frames.
- SocialGen_HI System 1 only takes RGB-D, so LiDAR attaches at the motion layer: a scan-aware velocity governor or local planner on W2 between System 1 and `/cmd_vel`, run in shadow mode first. The chassis `costmap` unit is stopped by default.

## Troubleshooting

| Symptom | Cause / fix |
|---------|-------------|
| `can't open file …/start_w2_realworld_server.py` / `没有那个文件或目录` | Server command run on the robot. Run on zy. |
| `[1]+ 已完成 … rmw_zenohd` right after start | A router already holds 7447; harmless. |
| Base does not move in smoke test | Chassis not in 自动模式, `domain_edge` stopped, wrong domain, e-stop latched, or `safety_envelope` stop. Fix before live. |
| Bridge waits forever on camera | Camera launched on a different `ROS_DOMAIN_ID`, or camera not started. |
| HTTP step fails | Proxy: set `NO_PROXY` for `192.168.110.35`; server not running; port typo. |
| `system_status` echo errors | Message type not installed on W2 (`chassis_external_msgs` missing); use the web API instead. |
| `fault_report` echo shows nothing | VOLATILE topic; only new faults appear. `运行记录` in the UI is a run log, not a fault list. |
| Run ends after a few steps | System 2 emitted STOP (policy decision; instruction/scene dependent). Not `--track-s`. |
| Long `[2,2,2,…]` / `[3,3,…]` turns | System 2 searching for the target; check the instruction wording and that the person is in view. |
| GPU OOM on load | Another server still holds the 32 GB card; kill 8087/8088 servers first. |
| `huggingface-cli` "command not found" or stub error | Use `hf download` with `HF_ENDPOINT=https://hf-mirror.com`. |
| flash-attn import/kernel error | Use `--attn sdpa` (RTX 5090 / sm_120). |

## Legacy paths (do not use for these models)

- `:8087` discrete Habitat-style client (`scripts/internnav_w2_bridge.py`) — no continuous System 1.
- H1 eval uses port 8023; Lift2S uses a separate RealSense bridge; LightNav-0 uses `~/LightNav-W2` WebSocket `:8051`.

## Finetuning (lab-scale)

`scripts/train_dual_system_a6000.sh`: single A6000 (48 GB) System 1 continuation with Qwen2.5-VL frozen (`--tune_mm_* False`). It trains the NextDiT head (`--system1 nextdit_async`) on InternData-N1 R2R trajectories (`traj_data/r2r`, LeRobot format). Settings: DeepSpeed ZeRO-2, bf16, gradient checkpointing, 384×384, `num_history 4`, `predict_step_num 32`, lr 1e-4 cosine. It is a smoke/lab recipe, not the 64-GPU paper recipe.
