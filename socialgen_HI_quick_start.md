# SocialGen_HI — W2-019 部署

**SocialGen_HI** 是针对动态障碍物和人机交互微调过的 InternVLA-N1 DualVLN。交互包括正面接近、机器人超越行人、进入房间、垂直方向会车，以及跟随行人。

zy 上的权重：`checkpoints/SocialGen_HI`  
（该名字是指向 `checkpoints/stage2-system1-NextDiT-20261204-3ep` 的符号链接）  
服务端：只在 zy，HTTP `:8088`  
机器人客户端：W2-019 上的 `~/internnav_w2_bridge_continuous.py`

机器人侧步骤与 SocialGen 相同。唯一的模型切换是第 4 步的权重路径。Bridge 没有模型参数，它使用 zy 服务当前加载的权重。

## 机器

| 角色 | 必须看到的提示符 | 不要在这里跑 |
|------|------------------|--------------|
| 模型服务 | zy 上的 `zy@…`（`192.168.110.35`） | 相机、bridge、bag |
| 机器人 | `fiveages@W2-019` | `start_w2_realworld_server.py` |

W2-019 没有 `~/SocialNav/InternNav`、没有 `.venv`、也没有权重。提示符是 `fiveages@W2-019` 就说明当前在机器人上。把服务启动命令贴进这个提示符，会出现「没有那个文件或目录」以及 `can't open file .../scripts/realworld/start_w2_realworld_server.py`。

```bash
ssh fiveages@192.168.110.69
# 用户 fiveages / 密码 123456
```

## 终端

| 标签 | 位置 | 保持运行 |
|------|------|----------|
| T-zy | zy 本机终端 | 模型服务 |
| T-Z1 | SSH 到 W2 | Zenoh router |
| T-W1 | 第二个 SSH | 头部相机 |
| T-W2c | 第三个 SSH | bridge |
| T-W4 | 第四个 SSH | rosbag（live 之前启动） |

浏览器打开底盘网页（`http://192.168.110.63:8080/` 或 `http://6.6.6.6:8080/`）。

## 1. 拷贝 bridge（zy，一次）

```bash
# 提示符：zy@…
scp /home/zy/internnav_w2/scripts/internnav_w2_bridge_continuous.py \
  fiveages@192.168.110.69:~/internnav_w2_bridge_continuous.py
```

## 2. Zenoh router（W2）

```bash
# 提示符：fiveages@W2-019
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp

ROS_DOMAIN_ID=0 setsid nohup ros2 run rmw_zenoh_cpp rmw_zenohd \
  > /tmp/z1_zenohd.log 2>&1 < /dev/null &
sleep 3; ss -lntp | grep 7447
```

通过：只有一个 `rmw_zenohd` 在监听 `7447`。不要再起第二个 router。

## 3. 底盘

Router 起来之后：打开底盘网页，外域设为 **77**，上肢 Zenoh router 为 `6.6.6.100:7447`，应用，然后打开 **自动模式**。若 **domain_edge** 已停止，启动它。不要启动 `zenoh_external`。

在 zy 上：

```bash
curl -sS http://192.168.110.63:8080/api/v1/chassis/system/units \
  | python3 -c "import json,sys;d=json.load(sys.stdin)['units'];print('domain_edge',d['domain_edge']['state'])"
curl -sS -X POST -H 'Content-Type: application/json' -d '{}' \
  http://192.168.110.63:8080/api/v1/chassis/system/units/domain_edge/start
```

## 4. SocialGen_HI 服务（只在 zy）

先腾出 GPU。一张卡同时只加载一个权重。若当前服务加载的是 InternNav 或 SocialGen，先 Ctrl+C 再启动本服务。

```bash
# 提示符必须是 zy@…，不能是 fiveages@W2-019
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

通过：`Loading checkpoint shards: 4/4` 以及 `[server] ready on http://0.0.0.0:8088/eval_dual`。  
加载时的 `depth_head` / `pretrained` 警告可以忽略。

另开一个 zy 终端：

```bash
curl -s http://127.0.0.1:8088/health
```

通过：`{"ok": true, ...}`。服务窗口保持打开。

## 5. 头部相机（W2）

这一步只启动相机，不加载 SocialGen_HI。

```bash
# 提示符：fiveages@W2-019
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77

ros2 launch orbbec_camera gemini_330_series_head.launch.py serial_number:=CPC9363000CZ
```

通过：`Gemini 336L connected`。`compressed_pub` / `theora` 报错可忽略。窗口保持打开。

## 5a. 查看头部相机画面（W2 桌面）

保持相机运行。在 **W2-019 的 NoMachine 桌面里**另开一个终端（不要用普通 SSH 会话），执行：

```bash
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77
ros2 run rqt_image_view rqt_image_view
```

在话题下拉框中选择 `/camera_head/color/image_raw`（raw，未压缩），确认画面随现场变化而更新。

## 6. 就绪检查与运动冒烟（W2）

```bash
source /opt/ros/jazzy/setup.bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77

ros2 topic list | grep -E 'camera_head/color/image_raw|cmd_vel|chassis'
ros2 topic info /cmd_vel -v
ros2 topic list | grep -i depth
curl -sS --connect-timeout 5 http://192.168.110.35:8088/health
```

通过：有相机话题、`/cmd_vel`、`/chassis/v1/*`，`/cmd_vel` 订阅数 ≥ 1，health 为 `ok: true`。

急停就绪、底盘处于自动模式、前方清空：

```bash
ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.08, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}"
```

底盘必须向前滚。Ctrl+C 之后：

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{}"
```

底盘不动就停。不要进入 live。

## 7. Dry-run（W2，轮子不动）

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

通过：`crop_aspect=…`、`resize=keep`、`img=960x720`。不要传 `--width` 或 `--height`。

## 8. 先录包，再 live（W2）

Live bridge 之前先开录包：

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

在 bridge 终端，手握急停。按要测的交互选用推荐指令：

| 场景 | 指令 |
|------|------|
| `following_human`（跟随） | Follow the pedestrian ahead while maintaining a safe distance behind him/her until he/she stops. |
| `frontal_approach`（迎面接近） | When a pedestrian blocks the passage, turn around and move back to make space. Wait for the pedestrian to pass, then continue toward your goal. |
| `perpendicular_traffic`（横穿人流） | Cross through the flow of pedestrians moving laterally in front of you safely. |
| `robot_overtaking`（机器人超越） | Approach the pedestrian from behind, overtake him/her safely and continue ahead of him/her. |
| `entering_room`（进门） | When a pedestrian blocks the doorway, turn around and move back to make space. Wait for the pedestrian to pass, then enter the room and continue toward your goal. |

所有场景都用 `--lin-x 0.35`。把 `INSTRUCTION` 换成对应场景的那一行，然后运行：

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

## 9. 停止并归档

Bridge 退出后 Ctrl+C 停止录包。速度清零：

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{}"
```

在 zy 上把 bag 目录名换成实际名称：

```bash
mkdir -p ~/SocialGen/rosbag/exports/rosbags_$(date +%Y%m%d)
scp -r fiveages@192.168.110.69:~/bags/socialgen_hi_cont_YYYYMMDD_HHMMSS \
  ~/SocialGen/rosbag/exports/rosbags_$(date +%Y%m%d)/
```

停止顺序：bridge、录包、相机、SocialGen_HI 服务、底盘、Zenoh router。
