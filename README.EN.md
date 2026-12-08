# InternNav DualVLN on FiveAges W2

This repository is **not** a fork of InternNav. It documents and scripts how to run **InternVLA-N1 DualVLN** on **W2-019** (upper body + Gemini 336L) and the **Linkhou S2** chassis (RK3588), with inference on a GPU workstation (**zy**).

Upstream InternNav: [InternRobotics/InternNav](https://github.com/InternRobotics/InternNav)

Chassis stack (`s2_chassis_ws`) is owned by the chassis bring-up owner. **Do not edit it** unless they ask. This repo only launches it as documented.

## Hardware (lab defaults / W2-019)

| Role | Host | IP | Login |
|------|------|-----|--------|
| DualVLN server | zy | `192.168.110.35` | `fiveages` |
| Upper body IPC | W2-019 | `192.168.110.69` (Wi‑Fi; wired often `6.6.6.100`) | `fiveages` / `123456` |
| Chassis SBC | linux (3588) | site-specific (e.g. `192.168.111.61`) | `linux` / `linux` |

ROS 2 **Jazzy**, `RMW_IMPLEMENTATION=rmw_zenoh_cpp`, `ROS_DOMAIN_ID=0`.  
Zenoh **router** on W2-019 (`rmw_zenohd`); chassis Distrobox is a **client** of that W2 router (e.g. `tcp/192.168.110.69:7447`).  
Head camera: **Orbbec Gemini 336L** (W2-019: `CPC9363000CZ`), topic `/camera_head/color/image_raw`.  
Do **not** run DualVLN on W2 (onboard GPU VRAM is insufficient).

## Navigation models

Three checkpoints share the W2-019 robot stack. Inference stays on zy. The bridge on the robot does not select the model; the zy server does. Load one checkpoint at a time.

| Model | What it is | Checkpoint on zy | Runbook |
|-------|------------|------------------|---------|
| **InternNav** | Original InternVLA-N1 DualVLN autonomous navigation | `checkpoints/InternVLA-N1-DualVLN` | [`internnav_quick_start.EN.md`](internnav_quick_start.EN.md) |
| **SocialGen** | Finetune for indoor scenes with dynamic obstacles | `checkpoints/InternVLA-N1-DualVLN-SocialGen-10k-3ep-20261115` | [`socialgen_quick_start.EN.md`](socialgen_quick_start.EN.md) |
| **SocialGen_HI** | Finetune for dynamic obstacles and human interaction: frontal approach, robot overtaking, entering a room, perpendicular traffic, following a person | `checkpoints/SocialGen_HI` | [`socialgen_HI_quick_start.EN.md`](socialgen_HI_quick_start.EN.md) |

Chinese runbooks: [`internnav_quick_start.md`](internnav_quick_start.md), [`socialgen_quick_start.md`](socialgen_quick_start.md), [`socialgen_HI_quick_start.md`](socialgen_HI_quick_start.md).

## Documents

| File | Use |
|------|-----|
| [`internnav_quick_start.EN.md`](internnav_quick_start.EN.md) | Deploy **InternNav** |
| [`socialgen_quick_start.EN.md`](socialgen_quick_start.EN.md) | Deploy **SocialGen** |
| [`socialgen_HI_quick_start.EN.md`](socialgen_HI_quick_start.EN.md) | Deploy **SocialGen_HI** |
| [`Quick_Start.md`](Quick_Start.md) | Combined runtime notes (all three models, chassis, bags) |
| [`docs/Installation_Guide.md`](docs/Installation_Guide.md) | Clone InternNav, **uv** env, weights, copy this repo’s scripts |
| [`docs/Architecture.md`](docs/Architecture.md) | Three-machine pipeline, Zenoh vs HTTP, action codes |
| [`docs/W2_Implementation.md`](docs/W2_Implementation.md) | Camera, rqt, chassis, pitfalls |

## Scripts

| Path | Description |
|------|-------------|
| `scripts/internnav_w2_bridge_continuous.py` | W2 RGB + depth → continuous DualVLN HTTP `:8088` → optional `/cmd_vel` (InternNav, SocialGen, SocialGen_HI) |
| `scripts/internnav_w2_bridge.py` | Legacy discrete client on `:8087` |
| `scripts/save_head_rgb.py` | Save one head RGB frame without a GUI |
| `scripts/bag_frames.py` | Extract frames / build a contact sheet from a rosbag |
| `scripts/bag_actions.py` | Recover the action sequence from `/cmd_vel`, with CSV export |

**rosbag archive:** every SocialGen bag is archived on zy at `~/SocialGen/rosbag/` (W2 `~/bags/` is staging only). Workflow: `Quick_Start.md` § W4.

Copy the bridge onto the IPC once:

```bash
scp scripts/internnav_w2_bridge_continuous.py fiveages@192.168.110.69:~/internnav_w2_bridge_continuous.py
```

## Quick start

Open the runbook for the checkpoint you intend to serve:

- Original navigation: [`internnav_quick_start.EN.md`](internnav_quick_start.EN.md)
- Dynamic obstacles: [`socialgen_quick_start.EN.md`](socialgen_quick_start.EN.md)
- Dynamic obstacles and human interaction: [`socialgen_HI_quick_start.EN.md`](socialgen_HI_quick_start.EN.md)

The model server runs on zy. Camera, chassis, and bridge run on W2-019.

## Related

Lift2S uses a separate integration: `internnav_arx_lift2s` (RealSense + different bridge). Do not mix ports with H1 eval (`h1_internvla_n1_async_cfg.py` uses **8023**). LightNav-0 on this robot is **`~/LightNav-W2`** (WebSocket `:8051`, not this DualVLN client).

## Demo

[W2 DualVLN demo (mp4)](docs/media/InternNav-W2.mp4)
