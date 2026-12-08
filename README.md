# InternNav DualVLN on FiveAges W2

本仓库**不是** InternNav 的 fork。它记录并脚本化如何在 **W2-019**（上半身 + Gemini 336L）与 **Linkhou S2** 底盘（RK3588）上运行 **InternVLA-N1 DualVLN**，推理在 GPU 工作站（**zy**）上完成。

上游 InternNav：[InternRobotics/InternNav](https://github.com/InternRobotics/InternNav)

底盘栈（`s2_chassis_ws`）由底盘负责人维护。**除非对方要求，不要改它。** 本仓库只按文档启动。

## 硬件（实验室默认 / W2-019）

| 角色 | 主机 | IP | 登录 |
|------|------|-----|------|
| DualVLN 服务端 | zy | `192.168.110.35` | `fiveages` |
| 上半身工控机 | W2-019 | `192.168.110.69`（Wi‑Fi；有线常见 `6.6.6.100`） | `fiveages` / `123456` |
| 底盘 SBC | linux（3588） | 按现场（例：`192.168.111.61`） | `linux` / `linux` |

ROS 2 **Jazzy**，`RMW_IMPLEMENTATION=rmw_zenoh_cpp`，`ROS_DOMAIN_ID=0`。  
Zenoh **router** 在 W2-019（`rmw_zenohd`）；底盘 Distrobox 是该 W2 router（例：`tcp/192.168.110.69:7447`）的 **client**。  
头部相机：**Orbbec Gemini 336L**（W2-019：`CPC9363000CZ`），话题 `/camera_head/color/image_raw`。  
**不要**在 W2 上跑 DualVLN（板载 GPU 显存不够）。

## 导航模型

三个权重共用 W2-019 的机器人栈。推理留在 zy。机器人上的 bridge 不选择模型，由 zy 的服务决定。同一时间只加载一个权重。

| 模型 | 是什么 | zy 上的权重 | 手册 |
|------|--------|-------------|------|
| **InternNav** | 原始 InternVLA-N1 DualVLN 自主导航 | `checkpoints/InternVLA-N1-DualVLN` | [`internnav_quick_start.md`](internnav_quick_start.md) |
| **SocialGen** | 面向含动态障碍物室内场景的微调 | `checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115` | [`socialgen_quick_start.md`](socialgen_quick_start.md) |
| **SocialGen_HI** | 面向动态障碍物和人机交互的微调：正面接近、机器人超越行人、进入房间、垂直方向会车、跟随行人 | `checkpoints/SocialGen_HI` | [`socialgen_HI_quick_start.md`](socialgen_HI_quick_start.md) |

英文手册：[`internnav_quick_start.EN.md`](internnav_quick_start.EN.md)、[`socialgen_quick_start.EN.md`](socialgen_quick_start.EN.md)、[`socialgen_HI_quick_start.EN.md`](socialgen_HI_quick_start.EN.md)。

## 文档

| 文件 | 用途 |
|------|------|
| [`internnav_quick_start.md`](internnav_quick_start.md) | 部署 **InternNav** |
| [`socialgen_quick_start.md`](socialgen_quick_start.md) | 部署 **SocialGen** |
| [`socialgen_HI_quick_start.md`](socialgen_HI_quick_start.md) | 部署 **SocialGen_HI** |
| [`Quick_Start.md`](Quick_Start.md) | 三模型合并的运行时笔记（底盘、录包） |
| [`docs/Installation_Guide.md`](docs/Installation_Guide.md) | 克隆 InternNav、**uv** 环境、权重、复制本仓库脚本 |
| [`docs/Architecture.md`](docs/Architecture.md) | 三机流水线、Zenoh vs HTTP、动作码 |
| [`docs/W2_Implementation.md`](docs/W2_Implementation.md) | 相机、rqt、底盘、坑点 |

## 脚本

| 路径 | 说明 |
|------|------|
| `scripts/internnav_w2_bridge_continuous.py` | W2 RGB + 深度 → 连续 DualVLN HTTP `:8088` → 可选 `/cmd_vel`（InternNav、SocialGen、SocialGen_HI） |
| `scripts/internnav_w2_bridge.py` | 旧的离散客户端，端口 `:8087` |
| `scripts/save_head_rgb.py` | 无 GUI 保存一帧头部 RGB |
| `scripts/bag_frames.py` | 从 rosbag 抽帧 / 生成拼图 |
| `scripts/bag_actions.py` | 从 `/cmd_vel` 反推动作序列并导出 CSV |

**rosbag 归档：** 所有 SocialGen bag 统一归档在 zy 的 `~/SocialGen/rosbag/`（W2 的 `~/bags/` 只作中转）。流程见 `Quick_Start.md` § W4。

将 bridge 拷到工控机一次：

```bash
scp scripts/internnav_w2_bridge_continuous.py fiveages@192.168.110.69:~/internnav_w2_bridge_continuous.py
```

## 快速开始

按要加载的权重打开对应手册：

- 原始导航：[`internnav_quick_start.md`](internnav_quick_start.md)
- 动态障碍物：[`socialgen_quick_start.md`](socialgen_quick_start.md)
- 动态障碍物与人机交互：[`socialgen_HI_quick_start.md`](socialgen_HI_quick_start.md)

模型服务跑在 zy。相机、底盘和 bridge 跑在 W2-019。

## 相关

Lift2S 另有集成：`internnav_arx_lift2s`（RealSense + 不同 bridge）。不要与 H1 eval 端口混用（`h1_internvla_n1_async_cfg.py` 用 **8023**）。本机 LightNav-0 是 **`~/LightNav-W2`**（WebSocket `:8051`，不是本 DualVLN 客户端）。

## Demo

[W2 DualVLN demo (mp4)](docs/media/InternNav-W2.mp4)
