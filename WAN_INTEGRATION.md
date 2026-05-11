# ViMax + Alibaba Cloud Wan Integration

## Why Wan over Google Veo?

| Feature | Google Veo 3.1 | Alibaba Wan 2.7 (Apr 2026) |
|---------|---------------|---------------------------|
| Max duration | 8 seconds | **15 seconds** |
| Resolution | 1080p | **1080p** |
| Audio sync | Yes | **Native audio sync** |
| Multi-shot | Yes | **Yes + prompt expansion** |
| I2V (first frame) | Yes | **Yes** |
| First+last frame | Yes | **Yes** |
| Reference-to-Video | No | **Yes (up to 5 references)** |
| Video editing | No | **Yes (natural language)** |
| Thinking Mode | No | **Yes (better prompt understanding)** |
| Character consistency | Basic | **Multi-reference locking** |
| Open source option | No | **Wan 2.1 open-sourced** |
| **Pricing** | **Expensive** | **$0.07-0.15/second** |
| **API key format** | Google AI | `sk-...` (DashScope) |

## How to Use

1. Clone ViMax
2. Copy `tools/video_generator_wan_alibaba_api.py` into the tools directory
3. Copy `configs/idea2video_wan.yaml` into the configs directory
4. Run with: `python main_idea2video.py --config configs/idea2video_wan.yaml`

## Models Available

| Model | Type | Best For |
|-------|------|----------|
| `wan2.1-t2v-turbo` | T2V | Fast drafts, 480p-720p |
| `wan2.1-t2v-plus` | T2V | Higher quality |
| `wan2.6-t2v` | T2V | Multi-shot cinematic, 1080p |
| `wan2.7-t2v` | T2V | **Latest, Thinking Mode, best quality** |
| `wanx2.1-i2v-turbo` | I2V | Animate images |
| `wan2.6-i2v` | I2V | First+last frame control |
| `wan2.7-i2v` | I2V | **Latest I2V** |

## API Key

Get your DashScope API key: https://dashscope.console.aliyun.com

API key format: `sk-...` or `tp-...` (token plan)
