# SocialGen_HI — W2-019 deployment

**SocialGen_HI** is InternVLA-N1 DualVLN finetuned for dynamic obstacles and human interaction. The interaction set includes frontal approach, the robot overtaking a person, entering a room, perpendicular traffic, and following a person.

Checkpoint on zy: `checkpoints/SocialGen_HI`  
(that name is a symlink to `checkpoints/stage2-system1-NextDiT-20261204-3ep`)  
Server: zy only, HTTP `:8088`  
Robot client: `~/internnav_w2_bridge_continuous.py` on W2-019

The robot steps match SocialGen. The checkpoint in step 4 is the only model switch. The bridge has no model argument; it uses whatever the zy server loaded.

## Machines

| Role | Prompt you must see | Do not run here |
|------|---------------------|-----------------|
| Model server | `zy@…` on zy (`192.168.110.35`) | camera, bridge, bag |
| Robot | `fiveages@W2-019` | `start_w2_realworld_server.py` |

W2-019 has no `~/SocialNav/InternNav`, no `.venv`, and no checkpoints. A prompt of `fiveages@W2-019` means you are on the robot. Pasting the server block into that prompt fails with “没有那个文件或目录” and `can't open file .../scripts/realworld/start_w2_realworld_server.py`.

```bash
ssh fiveages@192.168.110.69
```

## Terminals

| Label | Where | Keeps running |
|-------|--------|----------------|
| T-zy | local terminal on zy | model server |
| T-Z1 | SSH to W2 | Zenoh router |
| T-W1 | second SSH to W2 | head camera |
| T-W2c | third SSH to W2 | bridge |
| T-W4 | fourth SSH to W2 | rosbag, before live |

Open the chassis web UI in a browser (`http://192.168.110.63:8080/` or `http://6.6.6.6:8080/`).

## 1. Copy the bridge (zy, once)

```bash
# prompt: zy@…
scp /home/zy/internnav_w2/scripts/internnav_w2_bridge_continuous.py \
  fiveages@192.168.110.69:~/internnav_w2_bridge_continuous.py
```

## 2. Zenoh router (W2)

```bash
# prompt: fiveages@W2-019
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp

ROS_DOMAIN_ID=0 setsid nohup ros2 run rmw_zenoh_cpp rmw_zenohd \
  > /tmp/z1_zenohd.log 2>&1 < /dev/null &
sleep 3; ss -lntp | grep 7447
```

Pass: one `rmw_zenohd` listening on `7447`. Do not start a second router.

## 3. Chassis

After the router is up: open the chassis page, set the external domain to **77**, upper-body Zenoh router `6.6.6.100:7447`, apply, then enable **自动模式**. Start **domain_edge** if it is stopped. Do not start `zenoh_external`.

From zy:

```bash
curl -sS http://192.168.110.63:8080/api/v1/chassis/system/units \
  | python3 -c "import json,sys;d=json.load(sys.stdin)['units'];print('domain_edge',d['domain_edge']['state'])"
curl -sS -X POST -H 'Content-Type: application/json' -d '{}' \
  http://192.168.110.63:8080/api/v1/chassis/system/units/domain_edge/start
```

## 4. SocialGen_HI server (zy only)

Free the GPU first. One checkpoint occupies the 32 GB card. If a server is already serving InternNav or SocialGen, Ctrl+C it before this launch.

```bash
# prompt must be zy@…  — not fiveages@W2-019
cd ~/SocialNav/InternNav
source .venv/bin/activate

fuser -k 8087/tcp 8088/tcp 2>/dev/null || true
pkill -f 'scripts/realworld/start_w2_realworld_server.py' 2>/dev/null || true
pkill -f 'scripts/eval/start_server.py' 2>/dev/null || true
sleep 2

python scripts/realworld/start_w2_realworld_server.py \
  --model_path checkpoints/SocialGen_HI \
  --host 0.0.0.0 --port 8088 --device cuda:0 \
  --plan_step_gap 4 --attn sdpa \
  --fx 1170 --fy 1170 --cx 480 --cy 360 \
  --warmup_w 960 --warmup_h 720
```

Pass: `Loading checkpoint shards: 4/4` and `[server] ready on http://0.0.0.0:8088/eval_dual`.  
`depth_head` / `pretrained` warnings during load are expected.

In another zy shell:

```bash
curl -s http://127.0.0.1:8088/health
```

Pass: `{"ok": true, ...}`. Leave the server window open.

## 5. Head camera (W2)

This step is the camera launch. It does not load SocialGen_HI.

```bash
# prompt: fiveages@W2-019
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77

ros2 launch orbbec_camera gemini_330_series_head.launch.py serial_number:=CPC9363000CZ
```

Pass: `Gemini 336L connected`. `compressed_pub` / `theora` errors are harmless. Leave this window open.

## 5a. View the head camera (W2 desktop)

Leave the camera running. Open a separate terminal **inside W2-019’s NoMachine desktop**, not a plain SSH session, and run:

```bash
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77
ros2 run rqt_image_view rqt_image_view
```

In the topic dropdown, select `/camera_head/color/image_raw` (raw transport). Confirm the image updates as the scene changes.

## 6. Ready check and motion smoke (W2)

```bash
source /opt/ros/jazzy/setup.bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77

ros2 topic list | grep -E 'camera_head/color/image_raw|cmd_vel|chassis'
ros2 topic info /cmd_vel -v
ros2 topic list | grep -i depth
curl -sS --connect-timeout 5 http://192.168.110.35:8088/health
```

Pass: camera topic, `/cmd_vel`, `/chassis/v1/*`, `/cmd_vel` subscription count ≥ 1, health `ok: true`.

E-stop ready, chassis in 自动模式, space clear:

```bash
ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.08, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}"
```

The base must roll forward. Ctrl+C, then:

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{}"
```

If the base does not move, stop. Do not start a live run.

## 7. Dry-run (W2, wheels stay still)

```bash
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
  --instruction "Approach the person ahead, yield if they are crossing, and stop in front of them."
```

Pass: `crop_aspect=…`, `resize=keep`, `img=960x720`. Do not pass `--width` or `--height`.

## 8. Record, then live (W2)

Start the bag before the live bridge:

```bash
source /opt/ros/jazzy/setup.bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77
mkdir -p ~/bags

ros2 bag record -o ~/bags/socialgen_hi_cont_$(date +%Y%m%d_%H%M%S) \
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
```

In the bridge terminal, e-stop in hand. Pick the recommended instruction for the interaction you are testing:

| Case | Instruction |
|------|-------------|
| `following_human` | Follow the pedestrian ahead while maintaining a safe distance behind him/her until he/she stops. |
| `frontal_approach` | When a pedestrian blocks the passage, turn around and move back to make space. Wait for the pedestrian to pass, then continue toward your goal. |
| `perpendicular_traffic` | Cross through the flow of pedestrians moving laterally in front of you safely. |
| `robot_overtaking` | Approach the pedestrian from behind, overtake him/her safely and continue ahead of him/her. |
| `entering_room` | When a pedestrian blocks the doorway, turn around and move back to make space. Wait for the pedestrian to pass, then enter the room and continue toward your goal. |

All cases use `--lin-x 0.35`. Set `INSTRUCTION` to the row for your case, then run:

`following_human：`

```bash
INSTRUCTION="Follow the pedestrian ahead while maintaining a safe distance behind him/her until he/she stops."

python3 ~/internnav_w2_bridge_continuous.py \
  --host 192.168.110.35 --port 8088 \
  --rgb-topic /camera_head/color/image_raw \
  --depth-topic /camera_head/depth/image_raw \
  --no-use-sim-time --max-steps 80 \
  --lin-x 0.35 --yaw-rate 0.25 --track-s 1.2 \
  --instruction "$INSTRUCTION"
```

`frontal_approach:`

```bash
INSTRUCTION="Move towards the black chair and stop in front of it. When a pedestrian blocks the passage, turn around and move back to make space. Wait for the pedestrian to pass, then continue toward your goal."

python3 ~/internnav_w2_bridge_continuous.py \
  --host 192.168.110.35 --port 8088 \
  --rgb-topic /camera_head/color/image_raw \
  --depth-topic /camera_head/depth/image_raw \
  --no-use-sim-time --max-steps 80 \
  --lin-x 0.35 --yaw-rate 0.25 --track-s 1.2 \
  --instruction "$INSTRUCTION"
```

`perpendicular_traffic`:

```bash
INSTRUCTION="Cross through the flow of pedestrians moving laterally in front of you safely."

python3 ~/internnav_w2_bridge_continuous.py \
  --host 192.168.110.35 --port 8088 \
  --rgb-topic /camera_head/color/image_raw \
  --depth-topic /camera_head/depth/image_raw \
  --no-use-sim-time --max-steps 80 \
  --lin-x 0.35 --yaw-rate 0.25 --track-s 1.2 \
  --instruction "$INSTRUCTION"
```

`robot_overtaking`:

```bash
INSTRUCTION="Approach the pedestrian from behind, overtake him/her safely and continue ahead of him/her."

python3 ~/internnav_w2_bridge_continuous.py \
  --host 192.168.110.35 --port 8088 \
  --rgb-topic /camera_head/color/image_raw \
  --depth-topic /camera_head/depth/image_raw \
  --no-use-sim-time --max-steps 80 \
  --lin-x 0.55 --yaw-rate 0.25 --track-s 1.2 \
  --instruction "$INSTRUCTION"
```

`entering_room`:

```bash
INSTRUCTION="When a pedestrian blocks the doorway, turn around and move back to make space. Wait for the pedestrian to pass, then enter the room and continue toward your goal."

python3 ~/internnav_w2_bridge_continuous.py \
  --host 192.168.110.35 --port 8088 \
  --rgb-topic /camera_head/color/image_raw \
  --depth-topic /camera_head/depth/image_raw \
  --no-use-sim-time --max-steps 80 \
  --lin-x 0.35 --yaw-rate 0.25 --track-s 1.2 \
  --instruction "$INSTRUCTION"
```

## 9. Stop and archive

Ctrl+C the bag after the bridge exits. Zero the velocity:

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{}"
```

On zy, replace the bag folder name:

```bash
mkdir -p ~/SocialGen/rosbag/exports/rosbags_$(date +%Y%m%d)
scp -r fiveages@192.168.110.69:~/bags/socialgen_hi_cont_YYYYMMDD_HHMMSS \
  ~/SocialGen/rosbag/exports/rosbags_$(date +%Y%m%d)/
```

Stop order: bridge, bag, camera, SocialGen_HI server, chassis, Zenoh router.

## 10. Compress bags for cloud upload (zy)

Each bag folder becomes its own `.tar.gz`, so bags can be uploaded and downloaded one at a time. Set the date and case folder:

```bash
# prompt: zy@…
cd /home/zy/rosbags/rosbag_YYYYMMDD/<case>    # e.g. rosbag_20261210/frontal_approach

for bag in socialgen_hi_cont_*/; do
  bag=${bag%/}
  tar -I 'pigz -p 16' -cf "$bag.tar.gz" "$bag" \
    && gzip -t "$bag.tar.gz" \
    && echo "OK $bag.tar.gz" || echo "FAIL $bag"
done

sha256sum *.tar.gz > SHA256SUMS
sha256sum -c SHA256SUMS
du -sh *.tar.gz
```

Pass: one `OK` per bag and `OK` for every line of `sha256sum -c`. Upload the `*.tar.gz` files together with `SHA256SUMS`. The original bag folders stay in place; delete them only after the upload is confirmed.

After downloading, check and extract:

```bash
sha256sum -c SHA256SUMS
tar -I pigz -xf socialgen_hi_cont_YYYYMMDD_HHMMSS.tar.gz
```
