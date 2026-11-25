# Quick Start — InternNav DualVLN on W2-019

**仅运行时命令。** 不含克隆、uv 虚拟环境或权重下载。首次搭建见 [`docs/Installation_Guide.md`](docs/Installation_Guide.md)。长文：`~/Documents/Unofficial_Guide/Pre_知识库/InternNav_真机部署_CH.md`。

| ID | 机器 | 提示符 / UI | 角色 |
|----|------|-------------|------|
| **Z1** | W2-019 | `fiveages@W2-019` | Zenoh **router**（`rmw_zenohd`） |
| **C1** | 底盘网页 | 浏览器 | AMR 栈 + **自动模式**（W2 的 Zenoh **client**） |
| **S1** | zy（GPU） | zy 本机 | DualVLN HTTP `:8087`（uv `.venv`） |
| **W1** | W2-019 | `fiveages@W2-019` | 头部 Orbbec 相机（**domain 77**） |
| **W2** | W2-019 | `fiveages@W2-019` | 检查 / `/cmd_vel` 冒烟 / bridge |
| **W3** | W2 NoMachine | 桌面终端 | `rqt_image_view` |
| **W4** | W2-019 | `fiveages@W2-019` | `ros2 bag record`（SocialGen **必录**） |
| **A1** | zy（GPU） | zy 本机 | 归档到 `~/SocialGen/rosbag/SocialGen_<N>_data/` |

Dry-run 与 live **必须**在 **W2-019** 上跑，不要在 zy。Live 前急停。`--no-tuck`（**禁止** `--tuck-body`）。**只**跑一个 `rmw_zenohd` — 在底盘接入前于 W2 启动。

## 终端分工 — 哪条命令在哪个终端跑

七个终端，按顺序开。每个都**保持开着**，不要拿一个终端兼做两种角色。

| # | 终端 | 机器 | 运行内容 | 保持运行？ |
|---|------|------|----------|-----------|
| 1 | `Z1` | W2 SSH ① | Zenoh router `rmw_zenohd` | 是，直到最后 |
| 2 | `C1` | 浏览器（NoMachine 或本机） | 底盘网页 → 参数配置 + 自动模式 | 页面可关，服务仍跑 |
| 3 | `S1` | **zy** 终端 | `start_server.py`（DualVLN HTTP `:8087`） | 是，每个模型一份 |
| 4 | `W1` | W2 SSH ② | Orbbec 头部相机 launch | 是 |
| 5 | `W2` | W2 SSH ③ | 检查 → 冒烟 → **bridge（dry-run / live）** | 是，跑车期间 |
| 6 | `W4` | W2 SSH ④ | `ros2 bag record`（**每次 SocialGen 运行必录**） | bridge 前开、bridge 退出后停 |
| 7 | `A1` | **zy** 终端 | 归 bag + 分析结果到 `~/SocialGen/rosbag/SocialGen_<N>_data/` | 每次运行结束后 |

`S1` 必须是**你自己的**终端，不要用编辑器托管的后台终端——那个 shell 一关，服务端就死，W2 会报 `Connection refused`。

**数据归档位置：** 每次 SocialGen 实验归档到 **zy** 的 `/home/zy/SocialGen/rosbag/SocialGen_<N>_data/`（bag + `analysis/` + 视频）。W2 上的 `~/bags/` 只是中转目录。详见 § W4。

## 运行手册

### A. 原版 InternNav（基座 DualVLN）

| 步骤 | 终端 | 命令 |
|------|------|------|
| 1 | `Z1` | Zenoh router（见 § Z1） |
| 2 | `C1` | 参数配置 → 应用 → **自动模式**（见 § C1b） |
| 3 | `S1` | `start_server.py`（见 § S1） |
| 4 | `W1` | `ros2 launch orbbec_camera …`（见 § W1） |
| 5 | `W2` | 就绪检查 + `/cmd_vel` 冒烟（见 § W2） |
| 6 | `W2` | dry-run，`--model-path checkpoints/InternVLA-N1-DualVLN --dry-run` |
| 7 | `W2` | live：同一命令去掉 `--dry-run` |

### B. 微调 SocialGen（必须录 rosbag）

| 步骤 | 终端 | 命令 |
|------|------|------|
| 1–2 | — | 仅当底盘/W2 断过电才需要，否则跳过 |
| 3 | `S1` | **重启**服务端（`Ctrl+C` 后重跑）——5090 一次只能挂一个 agent |
| 4 | `W2` | dry-run，`--model-path checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115 --dry-run` |
| 5 | `S1` | live 前**再重启**一次服务端 |
| 6 | `W4` | dry-run **之后**才开始录制 `ros2 bag record -o ~/bags/socialgen_$(date +%Y%m%d_%H%M%S) …`（§ W4） |
| 7 | `W2` | live：同一命令去掉 `--dry-run`（此时 bag 已在录） |
| 8 | `W4` | bridge 退出**之后**再 `Ctrl+C` 停录制 |
| 9 | `A1` | `ros2 bag info` 校验后拷进 zy 的 `~/SocialGen/rosbag/SocialGen_<N>_data/`（§ W4） |

基座 ↔ SocialGen 切换**一定**要重启服务端；跳过就会 `/agent/init` → HTTP 500（OOM）。dry-run 已经用掉那唯一一次 init，所以第 6 步不能省。

### C. SocialGen 换一条新指令

流程与 Runbook B 完全相同——**只有 `--instruction` 变了**。不重训、不换权重。

| 步骤 | 终端 | 命令 |
|------|------|------|
| 1 | `Z1`/`C1`/`W1` | 已在跑就复用 |
| 2 | `S1` | `Ctrl+C` 后重跑 `start_server.py`（重新 init） |
| 3 | `W2` | 用新 `--instruction` 跑 dry-run |
| 4 | `S1` | 再重启一次 |
| 5 | `W4` | 开始录制，bag 名带指令标签 |
| 6 | `W2` | 用新 `--instruction` 跑 live |
| 7 | `W4` | bridge 退出后 `Ctrl+C` |
| 8 | `A1` | 归档到 `~/SocialGen/rosbag/SocialGen_<N>_data/` |

```bash
# W2 —— 先 dry-run，再去掉 --dry-run 跑同一条命令
python3 ~/internnav_w2_bridge.py \
  --host 192.168.110.35 --port 8087 \
  --model-path checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115 \
  --rgb-topic /camera_head/color/image_raw \
  --no-use-sim-time --width 640 --height 480 \
  --instruction "Move towards the blue bin beside the door and stop in front of it." \
  --dry-run --no-tuck --max-steps 10
```

写指令的规则（比调模型参数更关键）：

- **起点就能看见的一个地标** ＋ 明确的停止条件：`"Move towards the blue bin beside the door and stop in front of it."`
- 保持与参考指令**相同的句式**（"Move towards the … and stop in front of it"）——SocialGen 就是在它上面微调的。换动词可以，换目标的*类型*（物体 / 路线 / 遥操）不行。
- 6–20 个英文词，不要 "please"，不要逐步遥操描述。
- 第 1 步时若目标不在视野内，`-1` WAIT 或先转向都是正常表现。

bag 名带上指令标签，方便 A/B 对比：`~/bags/socialgen_$(date +%Y%m%d_%H%M%S)_bluebin`。

**Domain ID。** 底盘网页有平台域 `0`（内部）与**外域 `77`**（联机）。`/chassis/v1/*` 与 `/cmd_vel` 在 **77**。相机 + bridge + rqt 须用 `ROS_DOMAIN_ID=77`。不同 domain ⇒ 同一 Zenoh router 上话题列表不同——属正常。

**建议顺序：** Z1 → C1（网页自动模式）→ S1 → W1（domain 77）→ W2 检查 + `/cmd_vel` 冒烟 → dry-run → 必要时重启服务端 → live。

---

## SSH

```bash
ssh fiveages@192.168.110.69
```

用户名 `fiveages`，密码 `123456`。提示符 `fiveages@W2-019`。打开 **三个** SSH（Zenoh + 相机 + bridge）。

---

## Z1 — Zenoh router（W2-019）

保持运行。底盘连到本机（`6.6.6.100:7447` 和/或 `192.168.110.69:7447`）。

```bash
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=0

ros2 run rmw_zenoh_cpp rmw_zenohd
```

期望出现 `tcp/6.6.6.100:7447` 和/或 `tcp/192.168.110.69:7447`。不要在 W1/W2 再起 `rmw_zenohd`。

---

## C1 — 底盘（网页栈 — 当前 W2-019）

**只选自动模式不够。** 底盘必须以 **client** 接入 W2 的 Zenoh router，否则不会出现 `/cmd_vel`，冒烟会卡在 `Waiting for at least 1 matching subscription(s)...`。

### C1a — 先确认 W2 上真实存在的 Zenoh IP

在 W2（任意 SSH）上，**不要**盲信网页默认值：

```bash
ip -4 -o addr show | awk '{print $2, $4}'
# 需要看到 6.6.6.100/...  或  192.168.110.69/...
ss -lntp | grep 7447    # rmw_zenohd 在听
ping -c1 -W1 192.168.110.63   # 底盘网页（Wi‑Fi）
ping -c1 -W1 6.6.6.100        # 6.6.6 网卡无 IP 时失败
ping -c1 -W1 6.6.6.6          # 6.6.6 有线网段上的底盘
```

### C1a′ — 恢复有线 `6.6.6.100`（首选，与过去一致）

`ethtool enp5s0 | grep 'Link detected'` 为 `yes` ⇒ **网线是好的**，只是接口在软件上被**断开**（设置里的开关关掉了）。已存配置是 `有线连接 1`（`enp5s0`，静态 `6.6.6.100/24`，自动连接已开），但没激活。

```bash
nmcli -t -f DEVICE,STATE,CONNECTION dev status | grep enp5s0
# enp5s0:ethernet:disconnected:      <-- 需要激活
nmcli con up "有线连接 1"           # 可能报 "Not authorized to control networking"
sudo nmcli con up "有线连接 1"      # 密码 123456
# 或图形界面：设置 → 网络 → 以太网 (enp5s0) → 打开开关
ip -4 -o addr show enp5s0           # 应出现 inet 6.6.6.100/24
ping -c2 6.6.6.6
```

`6.6.6.100` 能 ping 通后，把网页 **上肢 Zenoh Router IP** 改回 **`6.6.6.100`**（默认），端口 `7447`，**外域 Zenoh endpoint 留空**，应用，再点 **自动模式**。

| W2 实际有… | 网页 **上肢 Zenoh Router IP** 填… |
|------------|-----------------------------------|
| `6.6.6.100` 已起且底盘能 ping 通 | `6.6.6.100`（出厂默认，与过去一致） |
| 只有 Wi‑Fi `192.168.110.69`（兜底） | **`192.168.110.69`** |

仅 Wi‑Fi 的 W2 **没有** `6.6.6.100`；网页仍填 `6.6.6.100` → 底盘连不上 → `Unknown topic '/cmd_vel'`。优先恢复网线；只有有线确实恢复不了时才用 Wi‑Fi IP。

### C1b — 网页操作

打开：

- `http://192.168.110.63:8080/`（Wi‑Fi），或  
- `http://6.6.6.6:8080/`（仅当 6.6.6 链路可用）

1. 进入 **参数配置**（不要只看首页）。
2. 设置 / 确认：

| 项 | 必填 | 说明 |
|----|------|------|
| 平台 ROS 工作域 | `0` | 内部 AMR |
| 外域 ROS_DOMAIN_ID | **`77`** | 相机 + bridge + `/cmd_vel` |
| 上肢 Zenoh Router IP | **可达的 W2 IP**（见 C1a） | Client → W2 `rmw_zenohd` |
| 上肢 Zenoh 端口 | `7447` | |
| **外域 Zenoh endpoint (可选)** | **留空** | 只能是 `tcp/<host>:<port>` 或空。**不要**填 `77`（那是 domain）。填错 → 应用失败：`CHASSIS_EXTERNAL_ZENOH_ENDPOINT 格式应为 tcp/<host>:<port>`，**改动不会保存** |
| 模式（首页） | **自动模式** | 允许接收 `/cmd_vel` |

**为何以前不用改 Zenoh IP、现在要改？** 过去 live 时 W2 有线 `6.6.6.100` 在线，网页出厂默认 `6.6.6.100` 即可。现在该网卡常**不在**（只剩 Wi‑Fi `192.168.110.69`）。优先恢复 **6.6.6 网线/链路** 并保持默认；只有链路起不来时才把 IP 改成 `192.168.110.69`，且 endpoint **留空**。

3. 清空错误的 **外域 Zenoh endpoint**，点 **应用**。横幅不应再显示「有未应用更改」/ 红色格式错误。再重新点 **自动模式**。
4. 在 W2 domain 77 验收：

```bash
# 与 W2 检查相同环境（ROS_DOMAIN_ID=77）
ros2 topic list | grep -E 'cmd_vel|chassis'
ros2 topic info /cmd_vel -v
# 期望：Subscription count ≥ 1（如 chassis_domain_edge）
```

5. **如果 `ping 6.6.6.6` 通、但仍没有 `/cmd_vel`**，说明底盘侧车没起——点「应用」只写配置文件，不会启动服务。检查并启动：

```bash
curl -sS http://6.6.6.6:8080/api/v1/chassis/system/units \
  | python3 -c "import json,sys;d=json.load(sys.stdin)['units'];[print(k,v['state']) for k,v in d.items()]"
# domain_edge / costmap 必须是 running；显示 stopped "no matching process" 即侧车未启动

curl -sS -X POST -H 'Content-Type: application/json' -d '{}' \
  http://6.6.6.6:8080/api/v1/chassis/system/units/domain_edge/start
# 网页上对应「双域边车」的蓝色「启动」按钮
```

然后在 W2 确认：`ss -tn | grep 7447` 必须出现**非 loopback** 的对端 `6.6.6.6:xxxxx`。底盘上启动顺序：本机 `zenoh` router → `domain_edge` → `costmap`。**不要**启动 `zenoh_external`（那是第二个 router，会把本机 `zenoh` 顶掉）。

在此之前 **不要**去掉 `--dry-run` 跑冒烟/live。

**不要**在 W2 上 launch `linkhou_s2_description`（该包在底盘栈）。Distrobox 为**旧方案**，仅在底盘负责人仍要求时见附录。

---

## S1 — zy DualVLN 服务端

在 **zy** 本机（不要为这一步 SSH 到 W2）：

```bash
source ~/SocialNav/InternNav/.venv/bin/activate
cd ~/SocialNav/InternNav
python scripts/eval/start_server.py --host 0.0.0.0 --port 8087
```

期望 `Uvicorn running on http://0.0.0.0:8087`。zy 重启后必须重起。

**`/agent/init` 会无条件重新从磁盘加载模型**——即使同一个模型已经在显存里。所以规则是**每个服务端进程只 init 一次**：每次 dry-run / live 之前都要重启 `start_server.py`，不只是切换模型时。代码里没有卸载路由（`internnav/utils/comm_utils/server.py` 中 `# TODO: Add stop server route`）。同一进程第二次 init 会返回 **HTTP 500**（`torch.OutOfMemoryError`），因为第一个 agent 仍占着 32 GB 卡里的约 20–30 GB。

怀疑机器人之前，先这样判断：

```bash
nvidia-smi --query-compute-apps=pid,used_memory --format=csv
# 某个 PID 占约 30 GB = 残留 agent，重启服务端
```

**`[Errno 98] address already in use`** 表示已有旧服务端占着 8087。查看并杀掉：

```bash
pgrep -af 'scripts/eval/start_server.py'
ss -lntp | grep 8087
pkill -f 'scripts/eval/start_server.py'   # 或 kill <PID>
sleep 3
ss -lntp | grep 8087 || echo "8087 free"
```

每张 GPU **只跑一个**服务端。在你自己的终端里跑（想后台常驻就用 `nohup … > /tmp/internnav_server.log 2>&1 &`），不要从另一个 shell 再起一份。

---

## W1 — 头部相机（domain 77）

**与 Z1 分开的 SSH。** Z1 须已起来（`Detected running rmw_zenohd`）。

```bash
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77

ros2 launch orbbec_camera gemini_330_series_head.launch.py serial_number:=CPC9363000CZ
```

期望 Gemini 336L 已连接。raw RGB 可用时可忽略 `compressed_pub` / `theora`。

---

## W2 — 检查、冒烟、bridge

**再开一个** SSH。与 W1 相同环境（含 **`ROS_DOMAIN_ID=77`**），再加上：

```bash
export NO_PROXY="192.168.110.35,localhost,127.0.0.1"
export no_proxy="$NO_PROXY"
```

### 就绪检查

```bash
ros2 topic hz /camera_head/color/image_raw
ros2 topic list | grep -E 'camera_head/color/image_raw|cmd_vel|chassis'
ros2 topic info /cmd_vel -v
curl -sS --connect-timeout 5 http://192.168.110.35:8087/docs | head
ls ~/internnav_w2_bridge.py
```

需要：相机 + `/cmd_vel` + `/chassis/v1/*`，且 `/cmd_vel` **Subscription count ≥ 1**（如 `chassis_domain_edge`）。若只有相机话题，说明 domain 错了——见 [`docs/W2_Implementation.md`](docs/W2_Implementation.md)「图分裂」。

若缺少 bridge，从 zy：

```bash
scp ~/internnav_w2/scripts/internnav_w2_bridge.py fiveages@192.168.110.69:~/internnav_w2_bridge.py
```

### `/cmd_vel` 冒烟（急停就绪；已选自动模式；Subscription ≥ 1）

`ros2 topic pub --once` 会**一直等到**有订阅者。  
`Waiting for at least 1 matching subscription(s)...` = 底盘**未**加入当前 Zenoh/domain 图（回 C1a/C1b），不是 Twist 写错。

```bash
ros2 topic info /cmd_vel -v   # 先确认 Subscription count ≥ 1
ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.08, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}"
# Ctrl+C 后：
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{}"
```

车不动就**不要**去掉 `--dry-run`。

### 模型

| 模型 | `--model-path`（相对 zy 上 InternNav 工作目录） |
|------|------------------------------------------------|
| **原版** DualVLN | `checkpoints/InternVLA-N1-DualVLN` |
| **微调** SocialGen | `checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115` |

SocialGen 须含 `chat_template.json`（缺失则从基座复制）。优先 VLN 式指令（路标 + 停止），不要纯遥操短语。轮子能动 + `InternNav init OK` ⇒ 链路正确；找不到语言目标多为模型/场景/指令/步数（`-1` WAIT 在 W2 上不会低头）。

### Dry-run（不转轮）

```bash
# 原版 DualVLN
python3 ~/internnav_w2_bridge.py \
  --host 192.168.110.35 --port 8087 \
  --model-path checkpoints/InternVLA-N1-DualVLN \
  --rgb-topic /camera_head/color/image_raw \
  --no-use-sim-time --width 640 --height 480 \
  --instruction "Walk toward the black chair ahead and stop when close." \
  --dry-run --no-tuck --max-steps 10

# SocialGen（若刚跑过基座，先重启 S1）
python3 ~/internnav_w2_bridge.py \
  --host 192.168.110.35 --port 8087 \
  --model-path checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115 \
  --rgb-topic /camera_head/color/image_raw \
  --no-use-sim-time --width 640 --height 480 \
  --instruction "Walk toward the black chair ahead and stop when close." \
  --dry-run --no-tuck --max-steps 10
```

期望 `InternNav init OK` 与 `step N/10 … action=…`。退出时的 core dump 多为 rclpy 拆除噪声。

### Live

**跑之前先在 zy 上确认——dry-run 已经把唯一一次 init 用掉了：**

```bash
nvidia-smi --query-compute-apps=pid,used_memory --format=csv
# 占着约 30 GB 的 python PID 就是 dry-run 那个 agent：杀掉再重起 S1
pkill -f 'scripts/eval/start_server.py'; sleep 3
ss -lntp | grep 8087 || echo "8087 free"
```

然后按 § S1 重起服务端，等到 `Uvicorn running on http://0.0.0.0:8087`。**省掉这一步就是最常见的 live 失败：`/agent/init` → HTTP 500 `CUDA out of memory`。**

急停就绪；自动模式开。去掉 `--dry-run`：

```bash
# 原版 DualVLN
python3 ~/internnav_w2_bridge.py \
  --host 192.168.110.35 --port 8087 \
  --model-path checkpoints/InternVLA-N1-DualVLN \
  --rgb-topic /camera_head/color/image_raw \
  --no-use-sim-time --width 640 --height 480 \
  --instruction "Walk toward the black chair ahead and stop when close." \
  --no-tuck \
  --lin-x 0.15 --yaw-rate 0.25 --forward-m 0.25 --turn-deg 12 \
  --step-pause 0.0 --max-steps 100

# SocialGen
python3 ~/internnav_w2_bridge.py \
  --host 192.168.110.35 --port 8087 \
  --model-path checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115 \
  --rgb-topic /camera_head/color/image_raw \
  --no-use-sim-time --width 640 --height 480 \
  --instruction "Walk toward the black chair ahead and stop when close." \
  --no-tuck \
  --lin-x 0.15 --yaw-rate 0.25 --forward-m 0.25 --turn-deg 12 \
  --step-pause 0.0 --max-steps 100
```

腾出空间，观察首次 FORWARD/TURN。`Ctrl+C` 后：

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{}"
```

---

## W3 — rqt（头部 RGB）

Orbbec 话题：`/camera_head/color/image_raw`。用 W2 **NoMachine**（不要用 Cursor SSH）。

```bash
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
unset ZENOH_CONFIG_OVERRIDE
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=77
ros2 run rqt_image_view rqt_image_view
```

或从 zy 桌面：`ssh -Y fiveages@192.168.110.69`（需 `$DISPLAY`）。

无 GUI 保存一帧：

```bash
python3 ~/save_head_rgb.py --out /tmp/w2_head_rgb.png
```

---

## W4 — rosbag（每次 SocialGen 运行都录）

### rosbag 到底是什么

rosbag 是 ROS 2 的录制格式。`ros2 bag record` 订阅指定话题，把每条消息连同**接收时间戳**写进一个归档（本仓库用 **MCAP**），另外生成一个小的 `metadata.yaml` 索引；因此所有通道共用一条时间轴。`ros2 bag play` 按原始时间间隔重新发布。bag 是**被动旁路观测**——InternNav、bridge、底盘的运行方式与不录时完全一致。

对一次 SocialGen 运行，bag 同时回答两个问题：

- **策略看到了什么？** —— `/camera_head/color/image_raw`（原始 10 Hz 流）与 `/internnav/observation`（真正送进模型的那一帧缩放图）。
- **它决定了什么、底盘有没有执行？** —— `/internnav/step` + `/internnav/action`（模型输出）、`/cmd_vel`（实际下发的运动）、`/chassis/v1/odometry`（底盘是否真的动了）。

### 归档规则（强制）

**所有当前与将来的 SocialGen 数据都放在 zy 的 `/home/zy/SocialGen/rosbag/` 下**，一个实验一个数据包：

```
/home/zy/SocialGen/rosbag/
└── SocialGen_<N>_data/            # 一个实验一个数据包
    ├── <type>_<YYYYmmdd_HHMMSS>/  # bag 本体（mcap + metadata.yaml）
    ├── analysis/                  # model_steps.csv、cmd_vel_actions.csv、接触表、frames/
    └── <name>.mp4                 # 头部位姿相机视频（如果录了）
```

| 规则 | 说明 |
|---|---|
| 归档根目录 | `/home/zy/SocialGen/rosbag/` |
| 数据包 | `SocialGen_<N>_data/`——`SocialGen_1_data` 存放已归档的那次参考 episode |
| 包内 bag | `<type>_<YYYYmmdd_HHMMSS>/`，内含 `.mcap` + `metadata.yaml` |
| 包内分析 | `analysis/`——CSV、接触表、`frames/` |
| 录制主机 | W2-019（只有机器人会发布这些话题） |
| W2 的 `~/bags` | **仅中转**——跑完立刻拷到 zy，然后删除 |
| 保留策略 | 时间戳不复用、不覆盖；一次 episode 一个 bag |
| 参考样例 | `SocialGen_1_data/socialgen_20261125_161538`——81.4 s，2.1 GiB，12 个模型步，以 STOP 结束 |

命名：微调模型用 `socialgen_<timestamp>`，原版用 `base_<timestamp>`；对比指令时加后缀，如 `socialgen_20261125_161538_chairB`。

### 用哪个终端

**另开一个 SSH（第 4 个，`W4`）。** 环境与 W2 相同（domain 77）。先确认存储——3 分钟的 episode 约 5 GB：

```bash
ros2 bag list storage          # 应有 mcap / sqlite3
df -h ~                         # 需数 GB 空闲
ros2 topic list | grep image_raw
```

W2 上**没有** `/compressed` 话题（Orbbec 的 `compressed_pub` 插件加载失败），也没装 `topic_tools`，所以只能录原始 RGB 并限制体积。`1280x720` 原始 RGB = **2.76 MB/帧 → 27.6 MB/s**（10 Hz）：

| 时长 | 原始体积 |
|---|---|
| 60 s | 1.7 GB |
| 180 s | 5.0 GB |
| 480 s | 13.3 GB |

体积和时长**都要**设上限（真正的停止还是 `Ctrl+C`，这两个只是保险）。录制目录统一用 `socialgen_*` 前缀，方便后面归档：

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

只要画面和指令就去掉 `/tf /tf_static`。绝不要用 `-a`：会把雷达也录进去，体积成倍膨胀。

### 各话题内容

| 话题 | 类型 | 作用 |
|------|------|------|
| `/camera_head/color/image_raw` | `sensor_msgs/Image` | 相机原始流，10 Hz，1280×720 |
| `/internnav/observation` | `sensor_msgs/Image` | **真正送进模型的那一帧**（缩放后 640×480），是模型输入而不是相机输出 |
| `/internnav/action` | `std_msgs/Int32` | **模型给出的离散动作码**（0/1/2/3） |
| `/internnav/step` | `std_msgs/String` | 每步 JSON：`step`、`infer_s`、`action`、`action_name`、`raw`、`model_hz`、`camera_hz` |
| `/internnav/rate` | `std_msgs/String` | 1 Hz 心跳，含模型与相机实际频率 |
| `/cmd_vel` | `geometry_msgs/Twist` | 实际下发的运动脉冲 |
| `/chassis/v1/odometry` | `nav_msgs/Odometry` | 底盘是否真的动了 |

**模型并不按 10 Hz 取图。** bridge 是同步循环：取一帧 → 一次 HTTP `/step` → 执行一个动作 → 再取帧。模型输入频率 = `1 / (infer_s + 动作时长 + step_pause)`。`infer_s ≈ 0.3 s` + 0.85 s 转向时约 **0.9 Hz**；`infer_s ≈ 3.9 s` 时降到约 **0.2 Hz**。**约 90% 的相机帧被丢弃**——每步只用最新那一帧。

`/internnav/rate` 让这个频率在 bag 里可测，`/internnav/observation` 证明用的是哪一帧（注意**给路径加引号**——不加引号的 `~/bags/socialgen_*` 会展开成多个目录，所有 bag 工具都会报 `unrecognized arguments`）：

```bash
BAG=~/bags/socialgen_20261125_161538
ros2 bag play "$BAG" --topics /internnav/rate &
ros2 topic echo /internnav/rate --once

# 完整逐步表（动作 + 推理耗时 + 每步频率）
ros2 bag play "$BAG" --topics /internnav/step &
ros2 topic echo /internnav/step
```

顺序：**先开 bag → 再起 bridge → 跑车 → 停 bridge → `Ctrl+C` 停 bag。** 然后：

```bash
ros2 bag info "$BAG"
```

录制还在跑时 `Could not find metadata in bag directory` 是**正常现象**——`metadata.yaml` 只在关闭时写入。先停录制再看。

还要确认这一趟真的下发过运动指令：`/cmd_vel` 应有**数百条**。若只有 2 条，说明 bridge 在 init 就挂了、根本没进 step 循环。

```bash
ros2 bag play "$BAG" --topics /camera_head/color/image_raw   # 看帧
```

**`Could not find metadata in bag directory`** 说明你在查一个**还在录制**（或被强杀）的 bag。`metadata.yaml` 只在正常停止时写入。`Ctrl+C` 那个 `ros2 bag record` 终端，或按 PID 停：

```bash
pgrep -af 'ros2 bag record'
kill -INT <PID>          # SIGINT 等价 Ctrl+C，会落盘并写 metadata
sleep 5
ros2 bag info "$BAG"
```

**不要** `kill -9` 录制进程——bag 会变成读不出来的残留文件。

### A1 — 归档（每次运行结束立刻做）

录制进程关闭后 bag 才算完整。把它拷进**该实验的数据包**（在 **zy** 的 shell 里执行，不要在 W2 的 SSH 里）：

```bash
PKG=~/SocialGen/rosbag/SocialGen_2_data      # 下一次实验
mkdir -p "$PKG"
scp -r fiveages@192.168.110.69:'~/bags/socialgen_20261125_211910_bluebin' "$PKG/"
```

`-r` 必须带（bag 是目录）。然后校验，并清理 W2 上的中转副本：

```bash
# zy
ros2 bag info "$PKG/socialgen_20261125_211910_bluebin" | head -8

# W2 —— 确认拷贝无误后再删
rm -rf ~/bags/socialgen_20261125_211910_bluebin
```

结果怎么读：

| 观察 | 含义 |
|---|---|
| `/cmd_vel` 非零、里程计不变 | 底盘侧拦截（安全包络 / 模式），不是模型问题 |
| 里程计在动、动作重复 | 策略/场景/指令问题——对比基座与 SocialGen |
| `action = 0` 出现过早 | 过早 STOP |
| 只有 `angular.z` 反复变号 | 原地打转 |

每种变体（基座、SocialGen、指令 A/B）各留一个 bag，各自放进独立的 `SocialGen_<N>_data` 数据包。

### 分析工具（`internnav_w2/scripts/`）

在 W2 上用**系统 Python** 跑（需要 `rosbag2_py` + `cv2`），不要用 InternNav venv：

```bash
BAG=~/bags/socialgen_20261125_211910_bluebin
python3 ~/bag_frames.py "$BAG" --every 4.0 --limit 30 -o /tmp/sg_frames --sheet /tmp/sg_sheet.png
python3 ~/bag_actions.py "$BAG" --min-seg 0.15 --csv /tmp/sg_actions.csv
```

再把体积很小的分析结果拷进同一个数据包的 `analysis/`：

```bash
PKG=~/SocialGen/rosbag/SocialGen_2_data
mkdir -p "$PKG/analysis"
scp -r fiveages@192.168.110.69:'/tmp/sg_frames' \
       fiveages@192.168.110.69:'/tmp/sg_sheet.png' \
       fiveages@192.168.110.69:'/tmp/sg_actions.csv' \
       "$PKG/analysis/"
```

---

## 停止

1. Bridge（`Ctrl+C`）→ `/cmd_vel` 清零  
2. rqt  
3. 相机（W1）  
4. DualVLN（S1）  
5. 底盘网页会话（按需）  
6. Zenoh router（Z1）  

---

## 附录 — 旧版 Distrobox 底盘（可选）

仅当底盘负责人仍用 Distrobox `s2_chassis_ws`、不用网页栈时：

```bash
ssh linux@<底盘IP>
distrobox enter ubuntu24
echo "$ZENOH_CONFIG_OVERRIDE"
# 须为 client → tcp/192.168.110.69:7447 或 tcp/6.6.6.100:7447
ros2 launch linkhou_s2_description chassis_ros2_control.launch.py \
  can_iface:=bcan0 publish_robot_state:=false
```

当前 W2-019 请优先用上文 **C1 网页**。
