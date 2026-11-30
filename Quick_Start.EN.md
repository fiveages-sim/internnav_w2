# Quick Start — InternNav DualVLN on W2-019

**Runtime commands only.** No clone, uv venv, or weight download. First-time setup: [`docs/Installation_Guide.md`](docs/Installation_Guide.md). Long form: `~/Documents/Unofficial_Guide/Pre_知识库/InternNav_真机部署_EN.md`.


| ID     | Machine      | Prompt / UI       | Role                                                  |
| ------ | ------------ | ----------------- | ----------------------------------------------------- |
| **Z1** | W2-019       | `fiveages@W2-019` | Zenoh **router** (`rmw_zenohd`)                       |
| **C1** | Chassis web  | browser           | AMR stack + **自动模式** (Zenoh **client** of W2)         |
| **S1** | zy (GPU)     | on zy             | DualVLN HTTP `:8087` (uv `.venv`)                     |
| **W1** | W2-019       | `fiveages@W2-019` | Head Orbbec camera (**domain 77**)                    |
| **W2** | W2-019       | `fiveages@W2-019` | Checks / `/cmd_vel` smoke / bridge                    |
| **W3** | W2 NoMachine | desktop terminal  | `rqt_image_view`                                      |
| **W4** | W2-019       | `fiveages@W2-019` | `ros2 bag record` (**required** for SocialGen)        |
| **A1** | zy (GPU)     | on zy             | archive into `~/SocialGen/rosbag/SocialGen_<N>_data/` |


Dry-run and live **must** run on **W2-019**, not zy. E-stop before live. `--no-tuck` (never `--tuck-body`). **One** `rmw_zenohd` only — start on W2 before the chassis joins.

## Terminal map — what to run where

Seven terminals, in this order. Keep each one **open and running**; do not reuse a terminal for a different role.


| #   | Terminal | Machine                        | Runs                                                                 | Keep alive?                                  |
| --- | -------- | ------------------------------ | -------------------------------------------------------------------- | -------------------------------------------- |
| 1   | `Z1`     | W2 SSH #1                      | Zenoh router `rmw_zenohd`                                            | yes, until the very end                      |
| 2   | `C1`     | Browser (NoMachine or your PC) | Chassis web → 参数配置 + 自动模式                                            | page can close, services keep running        |
| 3   | `S1`     | **zy** terminal                | `start_server.py` (DualVLN HTTP `:8087`)                             | yes, per model                               |
| 4   | `W1`     | W2 SSH #2                      | Orbbec head camera launch                                            | yes                                          |
| 5   | `W2`     | W2 SSH #3                      | checks → smoke → **bridge (dry-run / live)**                         | yes, while driving                           |
| 6   | `W4`     | W2 SSH #4                      | `ros2 bag record` (**mandatory for every SocialGen episode**)        | start before the bridge, stop after it exits |
| 7   | `A1`     | **zy** terminal                | archive bag + analysis into `~/SocialGen/rosbag/SocialGen_<N>_data/` | after each run                               |


`S1` must be your **own** terminal, not an editor-managed background shell — if that shell is closed, the server dies and W2 gets `Connection refused`.

**Where data lives:** every SocialGen experiment is archived on **zy** at `/home/zy/SocialGen/rosbag/SocialGen_<N>_data/` (bag + `analysis/` + video). W2's `~/bags/` is staging only. See § W4.

## Runbooks



### A. Original InternNav (base DualVLN)


| Step | Terminal | Command                                                                |
| ---- | -------- | ---------------------------------------------------------------------- |
| 1    | `Z1`     | Zenoh router (§ Z1)                                                    |
| 2    | `C1`     | 参数配置 → 应用 → **自动模式** (§ C1b)                                           |
| 3    | `S1`     | `start_server.py` (§ S1)                                               |
| 4    | `W1`     | `ros2 launch orbbec_camera …` (§ W1)                                   |
| 5    | `W2`     | ready check + `/cmd_vel` smoke (§ W2)                                  |
| 6    | `W2`     | dry-run with `--model-path checkpoints/InternVLA-N1-DualVLN --dry-run` |
| 7    | `W2`     | live: same command, remove `--dry-run`                                 |




### B. Finetuned SocialGen (with mandatory rosbag)


| Step | Terminal | Command                                                                                             |
| ---- | -------- | --------------------------------------------------------------------------------------------------- |
| 1–2  | —        | only if the chassis/W2 was powered off; otherwise skip                                              |
| 3    | `S1`     | **restart** the server (`Ctrl+C`, relaunch) — one agent per 5090                                    |
| 4    | `W2`     | dry-run with `--model-path checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115 --dry-run`   |
| 5    | `S1`     | **restart** the server again before live                                                            |
| 6    | `W4`     | start `ros2 bag record -o ~/bags/socialgen_$(date +%Y%m%d_%H%M%S) …` (§ W4) — **after** the dry-run |
| 7    | `W2`     | live: same command, remove `--dry-run` (bag is already rolling)                                     |
| 8    | `W4`     | `Ctrl+C` the recorder **after** the bridge exits                                                    |
| 9    | `A1`     | `ros2 bag info`, then copy into `~/SocialGen/rosbag/SocialGen_<N>_data/` on zy (§ W4)               |


Switching base ↔ SocialGen **always** costs one server restart; skipping it gives `/agent/init` → HTTP 500 (OOM). The dry-run consumes the single init, so step 6 is not optional.

### C. SocialGen with a new prompt

Identical to Runbook B — **only** `--instruction` **changes**. No retraining, no new weights.


| Step | Terminal       | Command                                               |
| ---- | -------------- | ----------------------------------------------------- |
| 1    | `Z1`/`C1`/`W1` | reuse if already up                                   |
| 2    | `S1`           | `Ctrl+C` then relaunch `start_server.py` (fresh init) |
| 3    | `W2`           | dry-run with the new `--instruction`                  |
| 4    | `S1`           | restart again                                         |
| 5    | `W4`           | start the recorder, tag the bag with the prompt       |
| 6    | `W2`           | live with the new `--instruction`                     |
| 7    | `W4`           | `Ctrl+C` after the bridge exits                       |
| 8    | `A1`           | archive into `~/SocialGen/rosbag/SocialGen_<N>_data/` |


```bash
# W2 — dry-run first, then the same command without --dry-run
python3 ~/internnav_w2_bridge.py \
  --host 192.168.110.35 --port 8087 \
  --model-path checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115 \
  --rgb-topic /camera_head/color/image_raw \
  --no-use-sim-time --width 640 --height 480 \
  --instruction "Move towards the blue bin beside the door and stop in front of it." \
  --dry-run --no-tuck --max-steps 10
```

Prompt rules that matter more than the model:

- **One landmark that is visible from the start**, plus an explicit stop condition: `"Move towards the blue bin beside the door and stop in front of it."`
- Keep the **same sentence structure** as the reference prompt ("Move towards the … and stop in front of it") — SocialGen was finetuned on it. Changing verbs is fine; changing the *kind* of goal (object vs route vs teleop) is not.
- 6–20 words, English, no "please", no step-by-step teleop.
- If the target is not in view at step 1, expect `-1` WAIT or a turn first; that is normal.

Name the bag after the prompt so A/B comparisons stay clean: `~/bags/socialgen_$(date +%Y%m%d_%H%M%S)_bluebin`.

**Domain IDs.** Chassis web keeps platform domain `0` (internal) and **外域** `77` (multi-machine). `/chassis/v1/*` and `/cmd_vel` live on **77**. Camera + bridge + rqt must use `ROS_DOMAIN_ID=77`. Different domains ⇒ different `ros2 topic list` on the same Zenoh router — expected.

**Suggested order:** Z1 → C1 (web 自动模式) → S1 → W1 (domain 77) → W2 checks + `/cmd_vel` smoke → dry-run → restart server if needed → live.

---



## SSH

```bash
ssh fiveages@192.168.110.69
```

User `fiveages`, password `123456`. Prompt `fiveages@W2-019`. Open **three** SSH sessions (Zenoh + camera + bridge).

---



## Z1 — Zenoh router (W2-019)

Leave running. Chassis connects to this host (`6.6.6.100:7447` and/or `192.168.110.69:7447`).

```bash
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=0

ros2 run rmw_zenoh_cpp rmw_zenohd
```

Expect listen lines for `tcp/6.6.6.100:7447` and/or `tcp/192.168.110.69:7447`. Do **not** start another `rmw_zenohd` in W1/W2.

---



## C1 — Chassis (web stack — current W2-019)

**自动模式 alone is not enough.** The chassis must join W2’s Zenoh router as a **client**, or `/cmd_vel` never appears and smoke hangs on `Waiting for at least 1 matching subscription(s)...`.

### C1a — Pick the Zenoh IP W2 actually has

On W2 (any SSH), **before** trusting the web defaults:

```bash
ip -4 -o addr show | awk '{print $2, $4}'
# Need either 6.6.6.100/...  or  192.168.110.69/...
ss -lntp | grep 7447    # rmw_zenohd listening
ping -c1 -W1 192.168.110.63   # chassis web host (Wi‑Fi)
ping -c1 -W1 6.6.6.100        # fails if 6.6.6 iface has no IP
ping -c1 -W1 6.6.6.6          # chassis on the 6.6.6 wired LAN
```



### C1a′ — Restore the wired `6.6.6.100` (preferred; matches past runs)

`ethtool enp5s0 | grep 'Link detected'` → `yes` means **the cable is fine**; the interface is just administratively **disconnected** (Settings toggle off). The saved profile is `有线连接 1` (`enp5s0`, manual `6.6.6.100/24`, autoconnect on) but it is not active.

```bash
nmcli -t -f DEVICE,STATE,CONNECTION dev status | grep enp5s0
# enp5s0:ethernet:disconnected:      <-- needs activating
nmcli con up "有线连接 1"           # may fail: "Not authorized to control networking"
sudo nmcli con up "有线连接 1"      # password 123456
# GUI alternative: 设置 → 网络 → 以太网 (enp5s0) → toggle ON
ip -4 -o addr show enp5s0           # expect inet 6.6.6.100/24
ping -c2 6.6.6.6
```

Once `6.6.6.100` answers, set web **上肢 Zenoh Router IP** back to `6.6.6.100` (default), port `7447`, **外域 Zenoh endpoint empty**, Apply, 自动模式.


| If W2 has…                               | Set web **上肢 Zenoh Router IP** to…                   |
| ---------------------------------------- | ---------------------------------------------------- |
| `6.6.6.100` up and pingable from chassis | `6.6.6.100` (factory default, matches past bring-up) |
| only Wi‑Fi `192.168.110.69` (fallback)   | `192.168.110.69`                                     |


A Wi‑Fi-only W2 has **no** `6.6.6.100`; leaving the web on `6.6.6.100` → chassis never connects → `Unknown topic '/cmd_vel'`. Restore the cable first; use the Wi‑Fi IP only if the wired link cannot be recovered.

### C1b — Web UI

Open:

- `http://192.168.110.63:8080/` (Wi‑Fi), or  
- `http://6.6.6.6:8080/` (only if the 6.6.6 link is up)

1. Open **参数配置** (Parameter Configuration) — not only Home.
2. Set / confirm:


| Setting                    | Required                      | Notes                                                                                                                                                                                                   |
| -------------------------- | ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 平台 ROS 工作域                 | `0`                           | Internal AMR                                                                                                                                                                                            |
| 外域 ROS_DOMAIN_ID           | `77`                          | Camera + bridge + `/cmd_vel`                                                                                                                                                                            |
| 上肢 Zenoh Router IP         | **reachable W2 IP** (see C1a) | Client → W2 `rmw_zenohd`                                                                                                                                                                                |
| 上肢 Zenoh 端口                | `7447`                        |                                                                                                                                                                                                         |
| **外域 Zenoh endpoint (可选)** | **leave empty**               | Must be `tcp/<host>:<port>` or blank. **Never** put `77` here (that is the domain ID). Wrong value → Apply fails with `CHASSIS_EXTERNAL_ZENOH_ENDPOINT 格式应为 tcp/<host>:<port>` and **nothing is saved** |
| Mode (Home)                | **自动模式**                      | Enables accepting `/cmd_vel`                                                                                                                                                                            |


**Why change Zenoh IP now if we did not before?** Past live runs had W2 wired `6.6.6.100` up; factory web default `6.6.6.100` worked without edits. Today that iface is often **down** (only Wi‑Fi `192.168.110.69`). Prefer restoring the **6.6.6 cable/link** and keeping defaults; only then fall back to IP `192.168.110.69` with endpoint **empty**.

1. Clear any bad **外域 Zenoh endpoint**, click **应用**. Banner must **not** say 有未应用更改 / red format error. Then re-select **自动模式**.
2. On W2 domain 77, confirm join:

```bash
# same env as W2 checks (ROS_DOMAIN_ID=77)
ros2 topic list | grep -E 'cmd_vel|chassis'
ros2 topic info /cmd_vel -v
# Expect: Subscription count ≥ 1 (e.g. chassis_domain_edge)
```

1. **If** `/cmd_vel` **is still absent while ping** `6.6.6.6` **works**, the chassis sidecar is down — Apply only saves the file, it does not start it. Check and start:

```bash
curl -sS http://6.6.6.6:8080/api/v1/chassis/system/units \
  | python3 -c "import json,sys;d=json.load(sys.stdin)['units'];[print(k,v['state']) for k,v in d.items()]"
# domain_edge / costmap must be "running"; "stopped  no matching process" = sidecar never launched

curl -sS -X POST -H 'Content-Type: application/json' -d '{}' \
  http://6.6.6.6:8080/api/v1/chassis/system/units/domain_edge/start
# also visible in web UI as 双域边车 (blue 启动 button)
```

Then confirm on W2: `ss -tn | grep 7447` must show a **non-loopback** peer `6.6.6.6:xxxxx`. Startup order on the chassis matters: local `zenoh` router → `domain_edge` → `costmap`. Do **not** start `zenoh_external` (that is a second router and it kills the local `zenoh` unit).

Until that works, **do not** run smoke/live without `--dry-run`.

Do **not** launch `linkhou_s2_description` on W2 — that package lives on the chassis stack. Distrobox launch is **legacy**; see appendix only if the chassis owner still requires it.

---



## S1 — zy DualVLN server

On **zy** (not W2):

```bash
source ~/SocialNav/InternNav/.venv/bin/activate
cd ~/SocialNav/InternNav
python scripts/eval/start_server.py --host 0.0.0.0 --port 8087
```

Expect `Uvicorn running on http://0.0.0.0:8087`. After a zy reboot, always restart this.

`/agent/init` **reloads the model from disk unconditionally** — even for a model already in memory. So the rule is **one init per server process**: restart `start_server.py` before *every* dry-run or live run, not only when switching models. There is no unload route (`# TODO: Add stop server route` in `internnav/utils/comm_utils/server.py`). A second init on the same process returns **HTTP 500** (`torch.OutOfMemoryError`) because the first agent still holds ~20–30 GB of the 32 GB card.

Quick diagnosis before blaming the robot:

```bash
nvidia-smi --query-compute-apps=pid,used_memory --format=csv
# one PID with ~30 GB = a stale agent; restart the server
```

`[Errno 98] address already in use` means an older server still owns 8087. Check who, then kill it:

```bash
pgrep -af 'scripts/eval/start_server.py'
ss -lntp | grep 8087
pkill -f 'scripts/eval/start_server.py'   # or: kill <PID>
sleep 3
ss -lntp | grep 8087 || echo "8087 free"
```

Only **one** server per GPU. Run it in your own terminal (or `nohup … > /tmp/internnav_server.log 2>&1 &` if you want it detached); do not start a second copy from another shell.

---



## W1 — Head camera (domain 77)

**Separate SSH from Z1.** Z1 must already be up (`Detected running rmw_zenohd`).

```bash
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77

ros2 launch orbbec_camera gemini_330_series_head.launch.py serial_number:=CPC9363000CZ
```

Expect Gemini 336L connected. Ignore `compressed_pub` / `theora` if raw RGB works.

---



## W2 — Checks, smoke, bridge

**Another** SSH. Same env as W1 (`ROS_DOMAIN_ID=77`), plus:

```bash
export NO_PROXY="192.168.110.35,localhost,127.0.0.1"
export no_proxy="$NO_PROXY"
```



### Ready check

```bash
ros2 topic hz /camera_head/color/image_raw
ros2 topic list | grep -E 'camera_head/color/image_raw|cmd_vel|chassis'
ros2 topic info /cmd_vel -v
curl -sS --connect-timeout 5 http://192.168.110.35:8087/docs | head
ls ~/internnav_w2_bridge.py
```

Need: camera + `/cmd_vel` + `/chassis/v1/*`, and `/cmd_vel` **Subscription count ≥ 1** (e.g. `chassis_domain_edge`). If only camera topics appear, you are on the wrong domain — see [`docs/W2_Implementation.md`](docs/W2_Implementation.md) “Split graph”.

If the bridge is missing, from zy:

```bash
scp ~/internnav_w2/scripts/internnav_w2_bridge.py fiveages@192.168.110.69:~/internnav_w2_bridge.py
```



### `/cmd_vel` smoke (e-stop ready; 自动模式 on; Subscription ≥ 1)

`ros2 topic pub --once` **blocks** until a subscriber exists.  
`Waiting for at least 1 matching subscription(s)...` = chassis **not** on this Zenoh/domain graph (fix C1a/C1b), not a Twist syntax error.

```bash
ros2 topic info /cmd_vel -v   # Subscription count must be ≥ 1 first
ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.08, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}"
# Ctrl+C, then:
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{}"
```

If the base does not move, **do not** drop `--dry-run`.

### Models


| Model                   | `--model-path` (relative to InternNav cwd on zy)              |
| ----------------------- | ------------------------------------------------------------- |
| **Original** DualVLN    | `checkpoints/InternVLA-N1-DualVLN`                            |
| **Finetuned** SocialGen | `checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115` |


SocialGen needs `chat_template.json` (copy from base if missing). Prefer VLN-style instructions (landmarks + stop), not bare teleop phrases. Wheels + `InternNav init OK` ⇒ stack OK; missing a language goal is usually model/scene/prompt/steps (`-1` WAIT does not tilt the head on W2).

### Dry-run (no wheels)

```bash
# Original DualVLN
python3 ~/internnav_w2_bridge.py \
  --host 192.168.110.35 --port 8087 \
  --model-path checkpoints/InternVLA-N1-DualVLN \
  --rgb-topic /camera_head/color/image_raw \
  --no-use-sim-time --width 640 --height 480 \
  --instruction "Walk toward the black chair ahead and stop when close." \
  --dry-run --no-tuck --max-steps 10

# SocialGen (restart S1 first if you just ran base)
python3 ~/internnav_w2_bridge.py \
  --host 192.168.110.35 --port 8087 \
  --model-path checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115 \
  --rgb-topic /camera_head/color/image_raw \
  --no-use-sim-time --width 640 --height 480 \
  --instruction "Walk toward the black chair ahead and stop when close." \
  --dry-run --no-tuck --max-steps 10
```

Expect `InternNav init OK` then `step N/10 … action=…`. Exit core dump is often rclpy teardown noise.

### Live

**Pre-flight — the dry-run burned the only init.** Before the live run, on **zy**:

```bash
nvidia-smi --query-compute-apps=pid,used_memory --format=csv
# a python PID holding ~30 GB is the dry-run agent: kill it, then relaunch S1
pkill -f 'scripts/eval/start_server.py'; sleep 3
ss -lntp | grep 8087 || echo "8087 free"
```

Then relaunch § S1 and wait for `Uvicorn running on http://0.0.0.0:8087`. **Skipping this is the single most common live-run failure: `/agent/init` → HTTP 500 `CUDA out of memory`.**

E-stop in hand; 自动模式 on. Drop `--dry-run`:

```bash
# Original DualVLN
python3 ~/internnav_w2_bridge.py \
  --host 192.168.110.35 --port 8087 \
  --model-path checkpoints/InternVLA-N1-DualVLN \
  --rgb-topic /camera_head/color/image_raw \
  --no-use-sim-time --width 640 --height 480 \
  --instruction "Move toward the black chair ahead and stop in front of it." \
  --no-tuck \
  --lin-x 0.15 --yaw-rate 0.25 --forward-m 0.25 --turn-deg 12 \
  --step-pause 0.0 --max-steps 100

# SocialGen
python3 ~/internnav_w2_bridge.py \
  --host 192.168.110.35 --port 8087 \
  --model-path checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115 \
  --rgb-topic /camera_head/color/image_raw \
  --no-use-sim-time --width 640 --height 480 \
  --instruction "Find and move towards the black chair and stop in front of it." \
  --no-tuck \
  --lin-x 0.15 --yaw-rate 0.25 --forward-m 0.25 --turn-deg 12 \
  --step-pause 0.0 --max-steps 100
```

Clear space; watch first FORWARD/TURN. `Ctrl+C`, then:

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{}"
```

---



## W3 — rqt (head RGB)

Orbbec topic: `/camera_head/color/image_raw`. Use **NoMachine** on W2 (not Cursor SSH).

```bash
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77
ros2 run rqt_image_view rqt_image_view
```

Or from zy desktop: `ssh -Y fiveages@192.168.110.69` (needs `$DISPLAY`).

Save one frame without GUI:

```bash
python3 ~/save_head_rgb.py --out /tmp/w2_head_rgb.png
```

---



## W4 — rosbag (record every SocialGen episode)



### What a rosbag actually is

A rosbag is ROS 2's recording format. `ros2 bag record` subscribes to the topics you name and writes every message into one archive (here **MCAP**) plus a small `metadata.yaml` index; each message keeps its own receive timestamp, so all channels share a single clock. `ros2 bag play` republishes them at the original timing. The bag is **passive observation** — InternNav, the bridge, and the chassis behave exactly as they would without it.

For a SocialGen episode a bag answers two questions at once:

- **What did the policy see?** — `/camera_head/color/image_raw` (raw 10 Hz stream) and `/internnav/observation` (the exact resized frame handed to the model).
- **What did it decide, and did the base obey?** — `/internnav/step` + `/internnav/action` (model output), `/cmd_vel` (motion actually commanded), `/chassis/v1/odometry` (whether the base really moved).



### Archive policy (mandatory)

**All current and future SocialGen data lives under** `/home/zy/SocialGen/rosbag/` **on zy**, one data package per experiment:

```
/home/zy/SocialGen/rosbag/
└── SocialGen_<N>_data/            # one package per experiment
    ├── <type>_<YYYYmmdd_HHMMSS>/  # the bag itself (mcap + metadata.yaml)
    ├── analysis/                  # model_steps.csv, cmd_vel_actions.csv, contact sheet, frames/
    └── <name>.mp4                 # head-camera video, if one was taken
```


| Rule                    | Detail                                                                                        |
| ----------------------- | --------------------------------------------------------------------------------------------- |
| Archive root            | `/home/zy/SocialGen/rosbag/`                                                                  |
| Package                 | `SocialGen_<N>_data/` — `SocialGen_1_data` holds the archived reference episode               |
| Bag inside package      | `<type>_<YYYYmmdd_HHMMSS>/` containing the `.mcap` + `metadata.yaml`                          |
| Analysis inside package | `analysis/` — CSVs, contact sheet, `frames/`                                                  |
| Recording host          | W2-019 (only the robot publishes these topics)                                                |
| W2 `~/bags`             | **staging only** — transfer to zy right after the run, then delete                            |
| Retention               | Never overwrite or reuse a timestamp; one bag per episode                                     |
| Reference episode       | `SocialGen_1_data/socialgen_20261125_161538` — 81.4 s, 2.1 GiB, 12 model steps, ended in STOP |


Naming: `socialgen_<timestamp>` for the finetune, `base_<timestamp>` for the original DualVLN. Add a suffix when comparing prompts, e.g. `socialgen_20261125_161538_chairB`.

### Terminal and environment

**Separate SSH (4th session,** `W4`**).** Same env as W2 (domain 77). Check storage first — a 3-minute episode is ≈5 GB:

```bash
ros2 bag list storage          # expect mcap / sqlite3
df -h ~                         # need several GB free
ros2 topic list | grep image_raw
```

On W2 there is **no** `/compressed` topic (the Orbbec `compressed_pub` plugin fails to load) and `topic_tools` is **not** installed, so you must record raw RGB and cap it. Raw `1280x720` RGB = **2.76 MB/frame → 27.6 MB/s** at 10 Hz:


| Run length | Raw size |
| ---------- | -------- |
| 60 s       | 1.7 GB   |
| 180 s      | 5.0 GB   |
| 480 s      | 13.3 GB  |


Cap **both** size and duration (`Ctrl+C` is the real stop, these are just guards). Record into a staging dir named `socialgen_*` so the transfer step matches the archive policy:

```bash
mkdir -p ~/bags
ros2 bag record -o ~/bags/socialgen_$(date +%Y%m%d_%H%M%S) \
  --max-bag-size 3000000000 \
  --max-bag-duration 180 \
  /camera_head/color/image_raw \
  /internnav/observation /internnav/action /internnav/step /internnav/rate \
  /cmd_vel \
  /chassis/v1/odometry \
  /tf /tf_static
```

Drop `/tf /tf_static` if you only need frames + commands. Never use `-a`: it pulls in LiDAR and multiplies the size.

### What each topic contains


| Topic                          | Type                  | Why it matters                                                                            |
| ------------------------------ | --------------------- | ----------------------------------------------------------------------------------------- |
| `/camera_head/color/image_raw` | `sensor_msgs/Image`   | raw camera stream, 10 Hz, 1280×720                                                        |
| `/internnav/observation`       | `sensor_msgs/Image`   | **the exact resized frame sent to the model** (640×480) — its input, not the camera's     |
| `/internnav/action`            | `std_msgs/Int32`      | **the discrete action code** from the model (0/1/2/3)                                     |
| `/internnav/step`              | `std_msgs/String`     | JSON per step: `step`, `infer_s`, `action`, `action_name`, `raw`, `model_hz`, `camera_hz` |
| `/internnav/rate`              | `std_msgs/String`     | 1 Hz JSON heartbeat with model + camera rates                                             |
| `/cmd_vel`                     | `geometry_msgs/Twist` | the motion pulse actually commanded                                                       |
| `/chassis/v1/odometry`         | `nav_msgs/Odometry`   | whether the base really moved                                                             |


**The model does not consume 10 Hz.** The bridge is synchronous: one frame → one HTTP `/step` → one action → motion → repeat. Model input rate = `1 / (infer_s + action_duration + step_pause)`. With `infer_s ≈ 0.3 s` and a 0.85 s turn that is **~0.9 Hz**; with `infer_s ≈ 3.9 s` it falls to **~0.2 Hz**. About 90 % of camera frames are **never seen** — only the newest frame is taken at each step.

`/internnav/rate` makes that measurable from the bag, and `/internnav/observation` proves exactly which frame was used. Read the last values with (quote the path — an unquoted `~/bags/socialgen_*` expands to several directories and every bag tool then fails with `unrecognized arguments`):

```bash
BAG=~/bags/socialgen_20261125_161538
ros2 bag play "$BAG" --topics /internnav/rate &
ros2 topic echo /internnav/rate --once
```

To dump the whole step table (action + infer time + per-step rate):

```bash
ros2 bag play "$BAG" --topics /internnav/step &
ros2 topic echo /internnav/step
```

Then the bridge runs. If it fails at `/agent/init` with **HTTP 500**, that is almost always a stale agent on the GPU — restart `S1` (see § S1) and rerun. Do not debug the chassis or the bag.

Order: **start the bag → start the bridge → run → stop the bridge →** `Ctrl+C` **the bag.** Then:

```bash
ros2 bag info "$BAG"
```

`Could not find metadata in bag directory` while recording is still running is **normal** — `metadata.yaml` is only written on close. Stop the recorder first.

Sanity check that the run actually commanded motion: `/cmd_vel` should have **hundreds** of messages. A count of 2 means the bridge died at init and never entered the step loop.

```bash
ros2 bag play "$BAG" --topics /camera_head/color/image_raw   # eyeball frames
```

`Could not find metadata in bag directory` means you queried a bag that is **still recording** (or was killed). `metadata.yaml` is written only on clean shutdown. Either `Ctrl+C` the `ros2 bag record` terminal, or stop it by PID:

```bash
pgrep -af 'ros2 bag record'
kill -INT <PID>          # SIGINT = same as Ctrl+C, flushes and writes metadata
sleep 5
ros2 bag info "$BAG"
```

Never `kill -9` a recorder — the bag is left unreadable.

### A1 — Archive the episode (do this immediately after every run)

The bag is only finished once the recorder is closed. Copy it **into the experiment's data package** on **zy** (run this in a **zy** shell, not inside the W2 SSH):

```bash
PKG=~/SocialGen/rosbag/SocialGen_2_data      # next experiment
mkdir -p "$PKG"
scp -r fiveages@192.168.110.69:'~/bags/socialgen_20261125_211910_bluebin' "$PKG/"
```

`-r` is required — the bag is a directory. Then verify and clear the W2 staging copy:

```bash
# on zy
ros2 bag info "$PKG/socialgen_20261125_211910_bluebin" | head -8

# on W2 — only after the copy is verified
rm -rf ~/bags/socialgen_20261125_211910_bluebin
```

Reading the result:


| Observation                             | Meaning                                                    |
| --------------------------------------- | ---------------------------------------------------------- |
| `/cmd_vel` non-zero, odometry unchanged | chassis-side block (safety envelope / mode), not the model |
| odometry moves, same action repeats     | policy/scene/prompt issue — compare base vs SocialGen      |
| `action = 0` very early                 | premature STOP                                             |
| only `angular.z` flips sign             | spinning in place                                          |


Keep one bag per variant (base, SocialGen, prompt A/B), each inside its own `SocialGen_<N>_data` package.

### Analysis helpers (`internnav_w2/scripts/`)

Run these on W2 with the **system** Python (needs `rosbag2_py` + `cv2`), never the InternNav venv:

```bash
BAG=~/bags/socialgen_20261125_211910_bluebin
python3 ~/bag_frames.py "$BAG" --every 4.0 --limit 30 -o /tmp/sg_frames --sheet /tmp/sg_sheet.png
python3 ~/bag_actions.py "$BAG" --min-seg 0.15 --csv /tmp/sg_actions.csv
```

Copy the outputs into `analysis/` of the same package:

```bash
PKG=~/SocialGen/rosbag/SocialGen_2_data
mkdir -p "$PKG/analysis"
scp -r fiveages@192.168.110.69:'/tmp/sg_frames' \
       fiveages@192.168.110.69:'/tmp/sg_sheet.png' \
       fiveages@192.168.110.69:'/tmp/sg_actions.csv' \
       "$PKG/analysis/"
```

---



## Stop

1. Bridge (`Ctrl+C`) → zero `/cmd_vel`
2. rqt
3. Camera (W1)
4. DualVLN (S1)
5. Chassis web session as needed
6. Zenoh router (Z1)

---



## Appendix — legacy Distrobox chassis (optional)

Only if the chassis owner still uses Distrobox `s2_chassis_ws` instead of the web stack:

```bash
ssh linux@<chassis-ip>
distrobox enter ubuntu24
echo "$ZENOH_CONFIG_OVERRIDE"
# must be client → tcp/192.168.110.69:7447 or tcp/6.6.6.100:7447
ros2 launch linkhou_s2_description chassis_ros2_control.launch.py \
  can_iface:=bcan0 publish_robot_state:=false
```

On current W2-019 bring-up, prefer **C1 web** above.