# Perceptive SONIC 项目介绍视频

英文项目介绍，1920×1080、30 fps，约 2 分 35 秒。成片使用网站的青绿、橙色和灰蓝配色，包含本地合成的女性英文旁白、逐句字幕、原论文框图的分步呈现、仿真与实机演示。

## 文件

- `exports/perceptive-sonic-project-film.mp4`：带英文烧录字幕的成片。
- `exports/perceptive-sonic-clean.mp4`：同一影片的无烧录字幕版本，保留旁白和画面标签。
- `exports/perceptive-sonic.en.srt`：可单独编辑的英文字幕。
- `exports/narration.wav`：独立女声旁白。
- `exports/storyboard-preview.jpg`：分镜概览。
- `storyboard.json`：英文文案、章节、最低展示时长、声音配置。
- `timeline.json`：按实际配音生成的时间轴、逐句字幕时间和模块动画提示点。
- `narrate.py`：使用本地 Kokoro-82M 的 `af_heart` 美式英语女声生成旁白。
- `render.py`：从原始素材合成分镜、动画、转场并导出影片。
- `provenance.json`：素材、实验数字与声音来源记录。

## 剪辑结构

理念 → 冻结 SONIC 先验 → 地形 Teacher → 接触与净空目标 → 深度 Student 蒸馏 → 残差执行 → 跨地形仿真 → 不同动作 → Planner 实机 → VR 实机 → 结果与片尾。

主框图直接使用当前论文 Fig. 2（源文件 `figures/figure-1.pdf`），按实际旁白时间依次显示输入、冻结先验、Teacher 的高度图与足部查询、cross-attention、残差输出，以及 Student 和蒸馏连接。执行阶段最终回到完整框图。

视频不改变原素材的播放速度。短片段在需要时重复播放；两段实机镜头之间使用轻柔叠化。动画仅作用于图文、模块透明度与布局。原片及论文目录均未被修改。没有上传或公开发布。

## 本地修改与渲染

当前会话使用独立环境 `/tmp/perceptive-sonic-video-venv`，未改动训练环境。需要 FFmpeg、Poppler（`pdftoppm`）及 Python 的 Kokoro、PyTorch、SoundFile、Pillow、NumPy、OpenCV。模型与声音缓存在 `/tmp/perceptive-sonic-video-models`，旁白在 CPU 本地推理，不把文案发送到语音服务。

```bash
/tmp/perceptive-sonic-video-venv/bin/python website/project_video/narrate.py
/tmp/perceptive-sonic-video-venv/bin/python website/project_video/render.py --preview
/tmp/perceptive-sonic-video-venv/bin/python website/project_video/render.py
```

`narrate.py` 会复用 `audio/` 中的句子音频；修改文案时，删除对应句子及场景音频后重新运行。`render.py` 会复用 `cache/scene-*.mp4`；修改画面后需删除对应场景缓存，再渲染。可用 `--scene teacher` 单独渲染一个章节。

高清仿真素材来自本地 `policy/student/videos/G1_motions/`；其余短片使用网页已处理的素材。框图与接触/净空插图从相邻论文目录渲染到 `cache/`。

语音模型来源：[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M)，模型权重为 Apache 2.0 许可。这里未重新分发模型权重。
