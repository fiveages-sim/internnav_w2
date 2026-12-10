---
name: w2-navigation-model-deploy
description: >-
  Deploys and operates InternVLA-N1 DualVLN navigation checkpoints (InternNav,
  SocialGen, SocialGen_HI, and future finetunes) on FiveAges W2 humanoid robots
  (W2-019, W2-35, others) with the Linkhou S2 chassis, a zy GPU inference
  server, Zenoh ROS 2, rosbag recording, and bag archiving. Use when deploying,
  switching, or adding a navigation model; bringing up a new W2 robot; running
  dry-run or live tests; recording, pulling, or compressing rosbags; writing run
  records; or debugging the server, bridge, camera, chassis, Zenoh, motion
  stutter, early STOP, or LiDAR integration.
---

# W2 navigation model deployment

Repo: `/home/zy/internnav_w2` (docs + bridge scripts; not an InternNav fork).
Model code + weights: `~/SocialNav/InternNav` on zy (uv `.venv`).

## Architecture (one sentence each)

- **zy** (`192.168.110.35`, RTX 5090 32 GB) runs the model server. It never joins the robot ROS graph.
- **Robot** (W2-019 = `fiveages@192.168.110.69`, pwd `123456`) runs Zenoh router, head camera, bridge, rosbag. It has **no** InternNav code, `.venv`, or checkpoints.
- **Chassis** (Linkhou S2, RK3588; web UI `http://192.168.110.63:8080/` or `http://6.6.6.6:8080/`) exposes a filtered API into ROS domain **77** via `domain_edge`.
- **Bridge ↔ server** is HTTP (`:8088`, `/eval_dual`, `/health`), not ROS.

```
W2 head camera ──ROS──► bridge (W2) ──HTTP :8088──► start_w2_realworld_server.py (zy)
                          │  ◄── System 2 discrete actions / System 1 trajectory
                          └── /cmd_vel ──Zenoh, domain 77──► domain_edge ──► chassis
```

## Model registry

The bridge has no model argument; **the checkpoint the zy server loads is the model**. One checkpoint per GPU at a time.

| Model | Checkpoint (`~/SocialNav/InternNav/checkpoints/…`) | Purpose | Runbook |
|-------|------|---------|---------|
| InternNav | `InternVLA-N1-DualVLN` | Original DualVLN language navigation | `internnav_quick_start.EN.md` |
| SocialGen | `InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115` | Dynamic-obstacle finetune | `socialgen_quick_start.EN.md` |
| SocialGen_HI | `SocialGen_HI` → symlink to `stage2-system1-NextDiT-20261204-3ep` | Human-interaction finetune (5 cases) | `socialgen_HI_quick_start.EN.md` |

Chinese runbooks share the name without `.EN`. Combined notes: `Quick_Start.md`.

## Deployment workflow

Copy this checklist and track progress:

```
- [ ] 0. Confirm which machine each terminal is on (prompt check)
- [ ] 1. Copy bridge to robot (zy, once per bridge change)
- [ ] 2. Zenoh router on robot (exactly one on :7447)
- [ ] 3. Chassis: external domain 77, 自动模式, domain_edge running
- [ ] 4. Model server on zy (free GPU first) + /health ok
- [ ] 5. Head camera on robot
- [ ] 6. Ready check + /cmd_vel motion smoke test
- [ ] 7. Bridge dry-run (wheels still)
- [ ] 8. Start rosbag, THEN live bridge (e-stop in hand)
- [ ] 9. Stop, zero velocity, pull bag to zy, update run record
```

**0. Prompt rule.** `zy@…` runs only the server/pull/compress steps. `fiveages@W2-019` runs only robot steps. Pasting the server block on W2 fails with `can't open file …/start_w2_realworld_server.py` — that means wrong machine, not a broken install.

**1. Copy bridge (zy):**
```bash
scp /home/zy/internnav_w2/scripts/internnav_w2_bridge_continuous.py \
  fiveages@192.168.110.69:~/internnav_w2_bridge_continuous.py
```

**2. Zenoh router (robot):**
```bash
source /opt/ros/jazzy/setup.bash; source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE; export RMW_IMPLEMENTATION=rmw_zenoh_cpp
ROS_DOMAIN_ID=0 setsid nohup ros2 run rmw_zenoh_cpp rmw_zenohd \
  > /tmp/z1_zenohd.log 2>&1 < /dev/null &
sleep 3; ss -lntp | grep 7447
```
Pass: one `rmw_zenohd` on 7447. If a router already exists, the new one prints `[1]+ 已完成` and exits — that is fine.

**3. Chassis:** in the web UI set external domain **77**, upper-body router `6.6.6.100:7447`, apply, enable **自动模式**. Never start `zenoh_external`. Check/start `domain_edge` from zy:
```bash
curl -sS http://192.168.110.63:8080/api/v1/chassis/system/units \
  | python3 -c "import json,sys;d=json.load(sys.stdin)['units'];[print(k,v['state']) for k,v in d.items()]"
curl -sS -X POST -H 'Content-Type: application/json' -d '{}' \
  http://192.168.110.63:8080/api/v1/chassis/system/units/domain_edge/start
```
`{"error": "domain_edge is already running"}` is success.

**4. Server (zy only):**
```bash
cd ~/SocialNav/InternNav && source .venv/bin/activate
fuser -k 8087/tcp 8088/tcp 2>/dev/null || true
pkill -f 'scripts/realworld/start_w2_realworld_server.py' 2>/dev/null || true
pkill -f 'scripts/eval/start_server.py' 2>/dev/null || true
sleep 2
python scripts/realworld/start_w2_realworld_server.py \
  --model_path checkpoints/<CHECKPOINT> \
  --host 0.0.0.0 --port 8088 --device cuda:0 \
  --plan_step_gap 4 --attn sdpa \
  --fx 1170 --fy 1170 --cx 480 --cy 360 \
  --warmup_w 960 --warmup_h 720
```
Pass: `Loading checkpoint shards: 4/4` and `[server] ready on http://0.0.0.0:8088/eval_dual`; `curl -s http://127.0.0.1:8088/health` → `{"ok": true}`. Expected noise: `depth_head … meta parameter` warnings, `do_sample … temperature` warnings, warm-up `output 1 STOP…`, and 404s on `GET /` or `/json/version` (local port probes). `--attn sdpa` is mandatory on the 5090 (flash-attn has no sm_120 kernel).

**5. Camera (robot), domain 77:**
```bash
export ROS_DOMAIN_ID=77 RMW_IMPLEMENTATION=rmw_zenoh_cpp
ros2 launch orbbec_camera gemini_330_series_head.launch.py serial_number:=CPC9363000CZ
```
Pass: `Gemini 336L connected`. `compressed_pub`/`theora` errors are harmless. View with `ros2 run rqt_image_view rqt_image_view` from the **NoMachine desktop** (not SSH), topic `/camera_head/color/image_raw`.

**6. Ready check + smoke (robot, domain 77):** `/camera_head/color/image_raw`, `/cmd_vel` (≥1 subscriber), `/chassis/v1/*`, server health from W2 (`curl http://192.168.110.35:8088/health`). Then with e-stop ready:
```bash
ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.08}}"
# Ctrl+C, then
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{}"
```
If the base does not roll, **stop** — do not go live.

**7. Dry-run:** bridge with `--dry-run --max-steps 5`. Pass: `crop_aspect=1.333`, `resize=keep`, `img=960x720`. Never pass `--width/--height` (re-introduces stretch). A parked dry-run cannot prove navigation; the image never changes.

**8. Record, then live.** Start the bag first (see [reference.md](reference.md) for the topic list), then:
```bash
export NO_PROXY="192.168.110.35,localhost,127.0.0.1" no_proxy="192.168.110.35,localhost,127.0.0.1"
INSTRUCTION="<case instruction>"
python3 ~/internnav_w2_bridge_continuous.py \
  --host 192.168.110.35 --port 8088 \
  --rgb-topic /camera_head/color/image_raw \
  --depth-topic /camera_head/depth/image_raw \
  --no-use-sim-time --max-steps 80 \
  --lin-x 0.35 --yaw-rate 0.25 --track-s 1.2 \
  --instruction "$INSTRUCTION"
```
Watch for typos: `--port8088` (missing space) and words glued across line wraps (`alaptop`, `yousafely`) change the input. Log the instruction the bridge echoes, not the one typed.

**9. Stop order:** bridge → bag → camera → server → chassis → Zenoh router. Zero `/cmd_vel` after the bridge exits.

## SocialGen_HI case instructions (senior-engineer recommended)

| Case | Instruction |
|------|-------------|
| `following_human` | Follow the pedestrian ahead while maintaining a safe distance behind him/her until he/she stops. |
| `frontal_approach` | When a pedestrian blocks the passage, turn around and move back to make space. Wait for the pedestrian to pass, then continue toward your goal. |
| `perpendicular_traffic` | Cross through the flow of pedestrians moving laterally in front of you safely. |
| `robot_overtaking` | Approach the pedestrian from behind, overtake him/her safely and continue ahead of him/her. |
| `entering_room` | When a pedestrian blocks the doorway, turn around and move back to make space. Wait for the pedestrian to pass, then enter the room and continue toward your goal. |

Default `--lin-x 0.35`. Overtaking runs used 0.55.

## Adding a new model

1. Put weights in `~/SocialNav/InternNav/checkpoints/<name>` on zy (HF: `hf download …` with `HF_ENDPOINT=https://hf-mirror.com`; the old `huggingface-cli` stub fails). A short alias symlink is fine (`ln -sfn <long> <Alias>`).
2. Confirm the folder has 4 safetensors shards, config, processor files and `chat_template.json` (copy from the base model if missing).
3. Smoke-load with the step-4 command; `/health` must be ok.
4. Copy `socialgen_HI_quick_start.EN.md` → `<model>_quick_start.EN.md` (+ Chinese). Change only the title, description, checkpoint path and case instructions.
5. Add a row to the README model tables (EN + CN) and to the registry table above.
6. Dry-run, then live, then record bags under a new case folder.

## New robot (W2-35 or other)

The robot-side stack is identical. These values are per-robot — confirm each before running anything:

| Item | W2-019 value | Confirm for the new robot |
|------|--------------|----------------------------|
| SSH host | `fiveages@192.168.110.69` | IP/user/password |
| Head camera serial | `CPC9363000CZ` | `ros2 launch … serial_number:=` (list with `lsusb` / Orbbec tools) |
| Chassis web UI | `192.168.110.63:8080` | chassis IP |
| Upper-body router | `6.6.6.100:7447` | wired IP of the new IPC |
| External domain | 77 | pick a unique domain per robot on shared networks |
| Bridge file | `~/internnav_w2_bridge_continuous.py` | `scp` it once |

Replace every hard-coded IP in the commands with the new values. Keep zy as the server unless a new GPU host is set up (then copy `~/SocialNav/InternNav` + `.venv` + checkpoints there and update `--host` in the bridge).

## Data handling

- **Pull bags (zy):** `rsync -rt --mkpath --partial` from `fiveages@<robot>:~/bags/<bag>` into `/home/zy/rosbags/rosbag_YYYYMMDD/<case>/`, then verify with `rsync -rcn` (no transfers listed = match). SSH needs a password; non-interactive tools need `pexpect`.
- **Compress per bag** for cloud upload: `tar -I 'pigz -p 4' -cf <bag>.tar.gz <bag> && gzip -t <bag>.tar.gz`, then `sha256sum *.tar.gz > SHA256SUMS`.
- **Run record:** `/home/zy/rosbags/SocialGen_HI_following_human_run_record.md` — one section per case with date, then two tables (instruction/velocity; full bridge command). Number runs continuously; never delete earlier runs.

## Additional resources

- Bag topics, bridge internals, System 1/2 behaviour, motion stutter, LiDAR status, and the full troubleshooting table: [reference.md](reference.md)
