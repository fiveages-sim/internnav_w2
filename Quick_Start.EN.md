# Quick Start — InternNav DualVLN on W2-019

**Runtime commands only.** No clone, uv venv, or weight download. First-time setup: `[docs/Installation_Guide.md](docs/Installation_Guide.md)`. Long form: `~/Documents/Unofficial_Guide/Pre_知识库/InternNav_真机部署_EN.md`. Continuous DualVLN details: `~/Documents/Unofficial_Guide/Pre_知识库/socialgen_complete.md`.

| ID      | Machine      | Prompt / UI       | Role                                                                 |
| ------- | ------------ | ----------------- | -------------------------------------------------------------------- |
| **Z1**  | W2-019       | `fiveages@W2-019` | Zenoh **router** (`rmw_zenohd`) — **required after every W2 reboot** |
| **C1**  | Chassis web  | browser           | AMR stack + **自动模式** + `domain_edge` (Zenoh **client** of W2)       |
| **S1c** | zy (GPU)     | on zy             | **SocialGen continuous** HTTP `:8088` (`start_w2_realworld_server`)  |
| **S1**  | zy (GPU)     | on zy             | Legacy discrete DualVLN HTTP `:8087` (`start_server.py`)             |
| **W1**  | W2-019       | `fiveages@W2-019` | Head Orbbec camera (**domain 77**)                                   |
| **W2c** | W2-019       | `fiveages@W2-019` | Continuous bridge `internnav_w2_bridge_continuous.py`                |
| **W2**  | W2-019       | `fiveages@W2-019` | Legacy discrete bridge / checks / `/cmd_vel` smoke                   |
| **W3**  | W2 NoMachine | desktop terminal  | `rqt_image_view`                                                     |
| **W4**  | W2-019       | `fiveages@W2-019` | `ros2 bag record` (**required** for SocialGen)                       |
| **A1**  | zy (GPU)     | on zy             | archive bags under `~/SocialGen/rosbag/`                             |

Dry-run and live **must** run on **W2-019**, not zy. E-stop before live. **One** `rmw_zenohd` only — start on W2 before the chassis joins.

**Default path:** use **Runbook D** below (`:8088` continuous Sys1) for the original DualVLN checkpoint, SocialGen, and SocialGen_HI. The same robot steps apply to all three. The only model switch is `MODEL` in **D3**, and that command runs on **zy**. The old `:8087` discrete path (Runbooks A–C) is legacy.

## Terminal map — continuous SocialGen (recommended)

Keep each role in its **own** terminal.

| #   | Terminal | Machine                        | Runs                                                                 | Keep alive?                                  |
| --- | -------- | ------------------------------ | -------------------------------------------------------------------- | -------------------------------------------- |
| 0   | —        | **zy**                         | `scp` crop-aware continuous bridge to W2 (from zy, not from W2)      | once after bridge edits                      |
| 1   | `Z1`     | W2 SSH #1                      | Zenoh router `rmw_zenohd`                                            | yes, until the very end                      |
| 2   | `C1`     | Browser (NoMachine or your PC) | Chassis web → 参数配置 + 自动模式 + `domain_edge` running                   | page can close, services keep running        |
| 3   | `S1c`    | **zy** terminal                | `start_w2_realworld_server.py` (`:8088`)                             | yes                                          |
| 4   | `W1`     | W2 SSH #2                      | Orbbec head camera launch                                            | yes                                          |
| 5   | `W4`     | W2 SSH #3                      | `ros2 bag record` (**start before live bridge**)                     | start before the bridge, stop after it exits |
| 6   | `W2c`    | W2 SSH #4                      | continuous bridge dry-run → live                                     | yes, while driving                           |
| 7   | `A1`     | **zy** terminal                | pull bag → `~/SocialGen/rosbag/exports/rosbags_YYYYMMDD/`            | after each run                               |

`S1c` must be your **own** terminal — if that shell closes, the server dies and W2 gets `Connection refused`.

**Where data lives:** W2 `~/bags/` is staging. Archive on zy under `/home/zy/SocialGen/rosbag/exports/rosbags_YYYYMMDD/` (or `SocialGen_<N>_data/`).

## SSH (every W2 terminal starts here)

```bash
ssh fiveages@192.168.110.69
# user: fiveages   password: 123456   prompt: fiveages@W2-019
```

Open **four** SSH sessions for a full SocialGen continuous run: **Z1** (router), **W1** (camera), **W4** (bag), **W2c** (bridge). Plus one **zy** terminal for **S1c**.

---

## Runbook D — SocialGen continuous DualVLN (follow this)

### Open these terminals first (do not reuse one shell for two roles)

| Terminal label | Where you open it | Prompt you must see | Purpose |
| --- | --- | --- | --- |
| **T-zy-scp** | Cursor / local terminal **on zy** | `zy@…` | One-time `scp` of bridge |
| **T-Z1** | SSH → W2 | `fiveages@W2-019` | Zenoh router (keep alive) |
| **T-C1** | Browser | chassis web | 自动模式 + start `domain_edge` |
| **T-S1c** | Terminal **on zy** (not SSH) | `zy@…` + InternNav `.venv` | SocialGen server `:8088` |
| **T-W1** | SSH → W2 (#2) | `fiveages@W2-019` | Head camera (keep alive) |
| **T-smoke** | SSH → W2 (#3) or reuse **T-W2c** before live | `fiveages@W2-019` | Ready check + `/cmd_vel` smoke |
| **T-W4** | SSH → W2 (#4) | `fiveages@W2-019` | `ros2 bag record` |
| **T-W2c** | SSH → W2 (#5) | `fiveages@W2-019` | Bridge dry-run → live |
| **T-A1** | Terminal **on zy** | `zy@…` | Pull bag after the run |

SSH for every W2 terminal:

```bash
ssh fiveages@192.168.110.69
# user fiveages / password 123456 / prompt must be fiveages@W2-019
```

**Hard rules**

- The model server (`start_w2_realworld_server.py`) runs **only on zy**. The prompt must be `zy@…`. If the prompt is `fiveages@W2-019`, you are on the robot: that machine has no `~/SocialNav/InternNav`, no `.venv`, and no checkpoints. Do not run D3 there.
- Bridge / bag / camera / Zenoh run **on W2**. D4 is the head camera only.
- SocialGen port is **8088** (not 8087). Health: `curl -s http://192.168.110.35:8088/health`.
- Bridge file on W2: `~/internnav_w2_bridge_continuous.py` (continuous). Do **not** use `~/internnav_w2_bridge.py` for this runbook.
- **One** `rmw_zenohd` only. After every W2 reboot: D1 → D2 → D4 again.
- Crop contract: do **not** pass `--width 640 --height 480`. Expect `crop_aspect=… resize=keep` and `img=960x720`.

### Flow checklist (run top → bottom)

```
D0  T-zy-scp     scp bridge to W2
D1  T-Z1         Zenoh router
D2  T-C1         自动模式 + start domain_edge
D3  T-S1c        SocialGen server :8088 on zy
D4  T-W1         head camera
D5  T-smoke      ready check
D5b T-smoke      /cmd_vel smoke (must move)
D6  T-W2c        dry-run (topics only)
D7  T-W4         start bag record
D8  T-W2c        live bridge
D9  T-W4 + T-W2c stop bag; zero Twist
D10 T-A1         pull bag to zy
```

---

### D0 — Terminal **T-zy-scp** (machine: **zy**)

```bash
# ON ZY — prompt zy@…  (NOT fiveages@W2-019)
scp /home/zy/internnav_w2/scripts/internnav_w2_bridge_continuous.py \
  fiveages@192.168.110.69:~/internnav_w2_bridge_continuous.py
```

---

### D1 — Terminal **T-Z1** (machine: **W2** via SSH)

```bash
# ON W2 — prompt fiveages@W2-019
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp

ROS_DOMAIN_ID=0 setsid nohup ros2 run rmw_zenoh_cpp rmw_zenohd \
  > /tmp/z1_zenohd.log 2>&1 < /dev/null &
sleep 3; ss -lntp | grep 7447
# PASS: LISTEN … rmw_zenohd
# Do NOT run a second rmw_zenohd in another terminal.
```

---

### D2 — Terminal **T-C1** (browser) + optional curl on **zy**

`/cmd_vel` comes from chassis `domain_edge`, not from the camera. 自动模式 alone does not start it. Do this **after** D1.

1. Open `http://192.168.110.63:8080/` (or `http://6.6.6.6:8080/`).
2. **参数配置:** 外域 `77`, 上肢 Zenoh Router IP `6.6.6.100` (preferred), port `7447`, 外域 Zenoh endpoint **empty** → 应用.
3. Home → **自动模式**.
4. **进程管理** → **domain_edge / 双域边车** → if **已停止**, click **启动**.

Or from **zy**:

```bash
# ON ZY
curl -sS http://192.168.110.63:8080/api/v1/chassis/system/units \
  | python3 -c "import json,sys;d=json.load(sys.stdin)['units'];print('domain_edge',d['domain_edge']['state'])"
curl -sS -X POST -H 'Content-Type: application/json' -d '{}' \
  http://192.168.110.63:8080/api/v1/chassis/system/units/domain_edge/start
sleep 5
```

Do **not** start `zenoh_external`. `costmap` stopped is OK for smoke / SocialGen.

---

### D3 — Terminal **T-S1c** (machine: **zy**, keep this window open)

This is the only step that selects the model. D4–D8 stay the same for every checkpoint: the bridge talks to `:8088` and uses whatever this process loaded.

| Name | `MODEL` (relative to `~/SocialNav/InternNav` on zy) |
| --- | --- |
| Original InternNav | `checkpoints/InternVLA-N1-DualVLN` |
| SocialGen | `checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115` |
| SocialGen_HI | `checkpoints/SocialGen_HI` |

`SocialGen_HI` is a symlink to `checkpoints/stage2-system1-NextDiT-20261204-3ep`. Switching models means Ctrl+C this server and starting it again with the other `MODEL`. Do not start a second server while one is loaded (the 32 GB GPU holds one checkpoint).

**Always free the GPU before loading.** A leftover `:8088` / `:8087` process holds ~28 GiB; a second launch dies with `torch.OutOfMemoryError`, then the W2 bridge shows `Connection refused` on `:8088`.

```bash
# ON ZY — prompt must be zy@…   NEVER run this block on W2 (fiveages@W2-019)
cd ~/SocialNav/InternNav
source .venv/bin/activate

# --- pick exactly one ---
# MODEL=checkpoints/InternVLA-N1-DualVLN
# MODEL=checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115
MODEL=checkpoints/SocialGen_HI

# --- OOM recovery (run every relaunch) ---
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
fuser -k 8087/tcp 8088/tcp 2>/dev/null || true
pkill -f 'scripts/realworld/start_w2_realworld_server.py' 2>/dev/null || true
pkill -f 'scripts/eval/start_server.py' 2>/dev/null || true
sleep 2
nvidia-smi --query-gpu=memory.used,memory.free --format=csv
# PASS: memory.free roughly ≥ 28 GiB (only desktop chrome/cursor using a few hundred MiB)

python scripts/realworld/start_w2_realworld_server.py \
  --model_path "$MODEL" \
  --host 0.0.0.0 --port 8088 --device cuda:0 \
  --plan_step_gap 4 --attn sdpa \
  --fx 1170 --fy 1170 --cx 480 --cy 360 \
  --warmup_w 960 --warmup_h 720
# PASS: [server] ready on http://0.0.0.0:8088/eval_dual
# Sanity (other zy shell): curl -s http://127.0.0.1:8088/health
```

If you see `CUDA out of memory` / `Tried to allocate … Process … has 28.xx GiB`: kill that PID (`kill <pid>`), re-check `nvidia-smi`, then re-run this block. Do **not** continue to dry-run/live until `curl …:8088/health` returns `ok: true`.

`depth_head` / `pretrained` `UserWarning` lines during load are expected. Wait for `Loading checkpoint shards: 4/4` and `ready on http://0.0.0.0:8088`.

Preprocess: bridge center-crops **1280×720 → 960×720**; agent then resizes to 384. No stretch to 640×480.

---

### D4 — Terminal **T-W1** (machine: **W2** via SSH #2, keep alive)

Camera only. Do **not** `cd ~/SocialNav/InternNav` or start `start_w2_realworld_server.py` in this window. That server is D3, on zy.

```bash
# ON W2 — prompt fiveages@W2-019
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77

# Prefer foreground so you see "Gemini 336L connected".
ros2 launch orbbec_camera gemini_330_series_head.launch.py serial_number:=CPC9363000CZ
# If log says: "rmw_zenohd is not running, starting it before launching the camera."
# that auto-starts Zenoh (covers D1). Still do D2 (domain_edge) afterward.
```

Nohup alternative:

```bash
ROS_DOMAIN_ID=77 setsid nohup ros2 launch orbbec_camera gemini_330_series_head.launch.py \
  serial_number:=CPC9363000CZ > /tmp/w1_camera.log 2>&1 < /dev/null &
sleep 15
grep -aE 'Detected running rmw_zenohd|Gemini 336L connected|starting it before' /tmp/w1_camera.log
```

`compressed_pub` / `theora` ERROR lines are harmless (raw RGB/depth still work). **Do not** start a second `rmw_zenohd` if the camera already started one.

---

### D4a — View the head camera (W2 desktop)

Leave D4 running. Open a separate terminal **inside W2-019’s NoMachine desktop**, not a plain SSH session, and run:

```bash
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77
ros2 run rqt_image_view rqt_image_view
```

In the topic dropdown, select `/camera_head/color/image_raw` (raw transport). Confirm the image updates as the scene changes.

### D5 — Terminal **T-smoke** (machine: **W2** via SSH) — ready check

```bash
# ON W2 — prompt fiveages@W2-019
source /opt/ros/jazzy/setup.bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77

ss -tn | grep 7447 | grep -v 127.0.0.1          # expect peer 6.6.6.6
ros2 topic list | grep -E 'camera_head/color/image_raw|cmd_vel|chassis'
ros2 topic info /cmd_vel -v                       # Subscription count ≥ 1
ros2 topic list | grep -i depth                   # expect /camera_head/depth/image_raw
curl -sS --connect-timeout 5 http://192.168.110.35:8088/health
ls ~/internnav_w2_bridge_continuous.py
```

**PASS when:** camera + `/cmd_vel` + `/chassis/v1/`* exist; `/cmd_vel` has subscriber `chassis_domain_edge`; health JSON `ok: true`.

If camera exists but `/cmd_vel` is unknown → redo **D2** (`domain_edge`).  
If almost no topics → redo **D1** (Zenoh) or relaunch camera so it can auto-start the router.  
If `:8088` health fails / connection refused → **D3 OOM**: old server still holds VRAM or crashed; free GPU and relaunch D3 before dry-run.  
Do **not** curl `:8087` for SocialGen continuous.

---

### D5b — same **T-smoke** — `/cmd_vel` smoke (must move before live)

E-stop ready. Chassis **自动模式**. Clear space in front. If Er.207 / steering fault in chassis logs, clear that first.

```bash
# ON W2 — still domain 77
ros2 topic info /cmd_vel -v    # Subscription count must be ≥ 1
ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.08, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}"
# Base must roll forward. Ctrl+C, then:
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{}"
```

**FAIL → STOP.** Do not start bag / live until smoke moves the base.

---

### D6 — Terminal **T-W2c** (machine: **W2** via SSH) — dry-run (no wheels)

```bash
# ON W2 — prompt fiveages@W2-019
source /opt/ros/jazzy/setup.bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77
export NO_PROXY="192.168.110.35,localhost,127.0.0.1"
export no_proxy="$NO_PROXY"

python3 ~/internnav_w2_bridge_continuous.py \
  --host 192.168.110.35 --port 8088 \
  --rgb-topic /camera_head/color/image_raw \
  --depth-topic /camera_head/depth/image_raw \
  --no-use-sim-time --dry-run --max-steps 5 \
  --instruction "Find and move towards the orange chair and stop in front of it."
# PASS log lines:
#   crop_aspect=1.333… resize=keep
#   img=960x720
```

---

### D7 — Terminal **T-W4** (machine: **W2** via SSH #4) — start bag **before** live

```bash
# ON W2 — prompt fiveages@W2-019
source /opt/ros/jazzy/setup.bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77
mkdir -p ~/bags

ros2 bag record -o ~/bags/socialgen_cont_$(date +%Y%m%d_%H%M%S) \
  --max-bag-size 3000000000 --max-bag-duration 180 \
  --topics \
  /camera_head/color/image_raw \
  /internnav/observation \
  /internnav/step \
  /internnav/system2/discrete \
  /internnav/system2/pixel_goal \
  /internnav/system2/debug \
  /internnav/system1/path \
  /internnav/system1/debug \
  /cmd_vel \
  /chassis/v1/odometry
# Leave this running. Note the bag directory name.
```

---

### D8 — Terminal **T-W2c** again — live (e-stop in hand)

```bash
# ON W2 — same env as D6
python3 ~/internnav_w2_bridge_continuous.py \
  --host 192.168.110.35 --port 8088 \
  --rgb-topic /camera_head/color/image_raw \
  --depth-topic /camera_head/depth/image_raw \
  --no-use-sim-time --max-steps 80 \
  --lin-x 0.15 --yaw-rate 0.25 --track-s 1.2 \
  --instruction "Find and move towards the stack of yellow craters and stop in front of it."
# Do NOT pass --width / --height.
# PASS: crop_aspect=… resize=keep  and every step img=960x720
```

---

### D9 — stop recording / stop motion

On **T-W4**: `Ctrl+C` after the bridge exits.  
On **T-W2c** (or T-smoke):

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{}"
```

---

### D10 — Terminal **T-A1** (machine: **zy**) — archive bag

```bash
# ON ZY
mkdir -p ~/SocialGen/rosbag/exports/rosbags_$(date +%Y%m%d)
scp -r fiveages@192.168.110.69:~/bags/socialgen_cont_YYYYMMDD_HHMMSS \
  ~/SocialGen/rosbag/exports/rosbags_$(date +%Y%m%d)/
# replace YYYYMMDD_HHMMSS with the real bag folder name from T-W4
ros2 bag info ~/SocialGen/rosbag/exports/rosbags_*/socialgen_cont_*
```

### Quick verify after a good run

- Bridge: `crop_aspect` + `resize=keep` + `img=960x720`
- Bag `/internnav/observation` is **960×720** (not 640×480)
- `/internnav/step` has `instruction` + `preprocess.crop=true`
- Topics include `/internnav/system1/path` and `/internnav/system2/*`

Prompt style: one visible landmark + explicit stop; English; same VLN sentence pattern as finetune data.

**Domain IDs:** chassis internal `0`; camera / bridge / bag / `/cmd_vel` use `ROS_DOMAIN_ID=77`.

## Legacy runbooks (discrete `:8087` — not senior continuous path)

### A. Original InternNav (base DualVLN, discrete)

| Step | Terminal | Command                                                                |
| ---- | -------- | ---------------------------------------------------------------------- |
| 1    | `Z1`     | Zenoh router (§ Z1 / D1)                                               |
| 2    | `C1`     | 参数配置 → 应用 → **自动模式** (§ C1b)                                           |
| 3    | `S1`     | `start_server.py` (§ S1)                                               |
| 4    | `W1`     | `ros2 launch orbbec_camera …` (§ W1 / D4)                              |
| 5    | `W2`     | ready check + `/cmd_vel` smoke (§ W2)                                  |
| 6    | `W2`     | dry-run with `--model-path checkpoints/InternVLA-N1-DualVLN --dry-run` |
| 7    | `W2`     | live: same command, remove `--dry-run`                                 |

### B / C. Legacy discrete SocialGen (`internnav_w2_bridge.py` `:8087`)

Prefer **Runbook D**. Discrete path stretches RGB to 640×480 and chops Sys1 into Habitat actions — rejected for the continuous DualVLN ask. Details remain in § W2 Dry-run / Live below.

---

## Z1 — Zenoh router (W2-019)

Leave running. Chassis connects to this host (`6.6.6.100:7447` and/or `192.168.110.69:7447`). Prefer the **D1** `nohup` form after reboots. Foreground:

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

SSH to W2-019: `ssh fiveages@192.168.110.69`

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

Need: camera + `/cmd_vel` + `/chassis/v1/*`, and `/cmd_vel` **Subscription count ≥ 1** (e.g. `chassis_domain_edge`). If only camera topics appear, you are on the wrong domain — see `[docs/W2_Implementation.md](docs/W2_Implementation.md)` “Split graph”.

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

| Model | `--model-path` (relative to InternNav cwd on zy) |
| --- | --- |
| **Original** DualVLN | `checkpoints/InternVLA-N1-DualVLN` |
| **SocialGen** | `checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115` |
| **SocialGen_HI** | `checkpoints/SocialGen_HI` |

For a real-robot run, prefer Runbook D and set `MODEL` in D3. The discrete commands below still accept the same three paths via `--model-path` on the bridge, after restarting `start_server.py` on zy.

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

# SocialGen_HI — same command, only this path changes:
#   --model-path checkpoints/SocialGen_HI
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

Then relaunch § S1 and wait for `Uvicorn running on http://0.0.0.0:8087`. **Skipping this is the single most common live-run failure:** `/agent/init` **→ HTTP 500** `CUDA out of memory`**.**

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

# SocialGen_HI — same live command with:
#   --model-path checkpoints/SocialGen_HI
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

Cap **both** size and duration (`Ctrl+C` is the real stop, these are just guards). Record into a staging dir named `socialgen_`* so the transfer step matches the archive policy:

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