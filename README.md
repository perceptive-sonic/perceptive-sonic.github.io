# Perceptive SONIC 项目主页

纯 HTML / CSS / JavaScript，无需 npm 安装或构建。整个 `website/` 目录可独立作为静态网站部署；所有视频、字体、插图与论文均存放在本目录。

## 本地查看

在项目根目录运行：

```bash
python -m http.server 8000 --bind 127.0.0.1 --directory website
```

浏览器访问 <http://localhost:8000>。也可直接打开 `index.html`；推荐 HTTP 预览以获得更完整的浏览器能力。

## 网页分享包

分享包保留现有网页、MP4、图片、字体与论文，不重新编码媒体。仅排除页面未使用的 `assets/gifs/` 独立导出，以及旧压缩包和缓存；GIF 原文件仍保留在仓库中。

```bash
# 生成并校验 ZIP 和 tar.gz；超过 50 MB 时保留旧包，不降低画质。
python website/scripts/package_preview.py
```

## 文件

- `index.html`：英文项目主页，作者信息、演示、方法、结果、摘要与引用。
- `styles.css`：响应式视觉样式，手机端导航与无动画偏好适配。
- `app.js`：视频可见性播放、暂停、画廊筛选、视频弹窗、数据图表与引用复制。
- `resources.html`：论文与代码发布说明。尚未提供公开 GitHub / arXiv 地址，未生成虚构链接。
- `assets/videos/`、`assets/posters/`：适合网页使用的 H.264 视频和静态封面。
- `page-transitions.js`：页面内容的一次性滚动淡入；无主图动画或逐帧计时。
- `assets/perceptive_sonic_paper_baseline1_figure-1.pptx`：用户提供的原始主图源文件。
- `assets/figures/method-original.svg`：由该 PPTX 导出的完整矢量主图，只裁去幻灯片空白页边，不改原图排版；页面直接静态显示这张图。
- `assets/figures/method-static.webp`：同一 PPTX 导出的2400px无损页面展示图，避免滚动时反复处理复杂矢量滤镜；原始布局不变。
- `assets/figures/method.png`：保留的原论文图片。
- `assets/paper-palette.json`：论文主图配色，页面以青绿、橙色与灰蓝为主。
- `assets/paper/perceptive-sonic.pdf`：本地论文 `build/main.pdf` 快照，页面明确标注 working manuscript。
- `assets/terrain-results.json`：原论文逐地形评估数据快照。
- `assets/provenance.json`：文字、数据和素材来源记录。
- `assets/robot-favicon-16.png`、`robot-favicon-32.png`、`robot-favicon.ico`：透明背景卡通机器人标签图标，已在主页及资源页使用；原图与 imagegen 提示词保存在 `robot-favicon-source.png`、`robot-favicon-generation.json`。
- `previews/`：桌面端、手机端、结果区域和整页预览截图。
- `scripts/prepare_assets.py`：重新生成网页素材；仿真部分会优先调用 mjlab 素材清单。需要 `ffmpeg`、`ffprobe` 和 `pdftoppm`。
- `scripts/prepare_mjlab_gifs.py`：仅重建 mjlab 仿真演示，无需启动仿真或改动论文素材。
- `assets/mjlab-simulation.json`、`mjlab-simulation-provenance.json`：源录像、动作键、地形变体、裁剪时间、灰色无参考机器人设置及导出校验记录。
- `assets/gifs/mjlab-gray/`：与网页 MP4 对应的九段独立 GIF 文件；页面使用 `assets/videos/mjlab-gray/` 下的同片段静音 MP4，以减少加载体积。

## 素材与数据

首屏方法区显示用户提供的 `assets/perceptive_sonic_paper_baseline1_figure-1.pptx` 导出的同版无损 WebP，点击可查看完整矢量图，保留原图布局与连线，不添加动画覆盖层。下方按左侧醒目标题、右侧两句说明排列。实机视频来自本仓库 `selected_videos/`，仿真演示来自 mjlab 的 `v6_four_motions_L6_m29999_gray_noghost_rgbdepth_20261028` 目录，使用 L6、m29999 的灰色无参考机器人 RGB 录像，逐段截取后导出 MP4、GIF 和封面。未修改播放速度，去除音轨以便静音循环展示。四段 Planner 楼梯视频及封面做了温和的高光、中间调压低，处理参数记录在 `scripts/prepare_assets.py` 的 `VIDEO_FILTERS` 和 `assets/provenance.json` 中；每次都从原片处理，原片不变。六种地形在桌面端按两行三列同时展示，网格宽度限制为 720px，两组仿真动图均按前一版的 80% 尺寸展示；不同动作区包含正常行走、Turn-start jog、Injured-torso jog 和 Weakened walking。窄屏会减少列数。实机视频压缩到 720p，仿真片段为 480px 方形画面。视频进入可见区域后加载并静音循环播放，离开画面或切到后台时暂停；手动暂停后不会被自动重新播放。如果浏览器首次拦截自动播放，点击页面会重试。系统减少动态效果偏好仅用于滚动等界面动画。

仿真素材使用 `assets/mjlab-simulation.json` 中的源路径和时间窗，只裁剪画面并降低导出帧率，不改变播放速度。每段 GIF 与网页 MP4 对应同一段原片，未使用灰色化后处理去遮盖参考机器人。原目录不含虚弱步态，因此第四种动作从 v9/test 中选取 `walk_forward_weakend_sick_002__A002.pkl`，经原 mjlab 转换脚本格式转换后，用同一 `model_29999.pt`、L6 上楼梯、地形变体 15、seed 42、`--no-show-reference --uniform-gray-terrain` 补录。原始补录位于 `outputs/website_mjlab_gray_noghost_20261116/`，网页仍标注 Weakened walking。

仅重新生成仿真动图：

```bash
python website/scripts/prepare_mjlab_gifs.py
```

论文源目录默认为相邻的 `../perceptive_sonic_paper`。更新素材：

```bash
python website/scripts/prepare_assets.py
# 或显式指定论文位置
python website/scripts/prepare_assets.py --paper-root /path/to/perceptive_sonic_paper
```

总体实验数字来源于当前论文摘要、实验章节和表格。逐地形图表在 `app.js` 中嵌入 `terrainResults`，以支持直接从文件打开；更新数据时需同步 `assets/terrain-results.json` 和该数组。总体与 OOD 指标按 episode 加权，不能简单平均各地形百分比。正式发布前需更新论文快照、公开链接和 BibTeX 元数据。

## 视觉与发布

布局参考 [SuperMimic](https://supermimic.github.io/) 的大字号、留白与悬浮导航；配色取自论文方法主图（青绿 `#187C70`、橙色 `#BD6C29`、灰蓝 `#203342`），保留图中蓝色作为冻结模块的语义色。字体 Inter 与 Inter Tight 本地托管，许可证见 `assets/fonts/`。

发布时可将整个目录复制到 GitHub Pages 仓库根目录，或其他静态托管服务的站点目录。页面使用相对路径，兼容仓库子路径部署。本次仅制作本地文件，未发布到外部服务。

## 页面动效

主图保持原始布局，进入视口时从半透明状态自然淡入，左、中、右三块的显现区间略有重叠，显现程度直接跟随页面滚动位置：向下滚动逐渐显现，停止滚动就保持当前状态，向上滚动则回退。不移动模块或连线，不自动播放。支持的浏览器使用原生 CSS scroll timeline，仅合成三块遮罩的透明度，不运行主图滚动 JavaScript。后备实现只在尺寸变化时缓存布局，在实际滚动时合并更新到下一次绘制，没有持续逐帧循环、箭头流动或计时器。点击可查看完整矢量图。页面标题、实验卡片和展示区域保留一次性轻量淡入，按钮与视频卡片保留小幅悬停反馈。没有主图播放控制、流动高亮、自动平移或逐帧计时循环。系统设置“减少动态效果”时关闭界面过渡，页面内容仍完整可见。不改变演示视频的播放速度。
