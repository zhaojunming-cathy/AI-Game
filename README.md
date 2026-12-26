# MONTE CARLO ROYAL HOLD'EM — 殿堂级 3D 第一人称德州扑克

一款基于 **Vite + TypeScript + React + React Three Fiber (R3F) + Drei + Postprocessing + Zustand + Tailwind CSS + Web Audio API** 打造的超写实风格 3D 第一人称（FPV）无限注德州扑克（No-Limit Texas Hold'em）游戏，同桌全部 AI 对手由 **DeepSeek 大模型 (`deepseek-chat`)** 实时驱动心理博弈。

## 快速启动

```bash
# 安装依赖
npm install

# 配置 DeepSeek API Key（可选，也可直接在游戏开局面板中输入）
cp .env.example .env
# 编辑 .env 填入 VITE_DEEPSEEK_API_KEY=sk-...

# 启动本地开发服务器 (默认 http://localhost:5173/)
npm run dev

# 运行 WSOP / TDA 国际德州扑克规则单元测试
npm test

# 构建生产版本
npm run build

# 一键安全构建并发布到 GitHub Pages（自动剥离本地 .env 私钥并运行单测）
npm run deploy
```

> **线上试玩地址（GitHub Pages）**：https://zhaojunming-cathy.github.io/AI-Game/
>
> 仓库已配置 `.github/workflows/deploy-pages.yml`（推送 `main` 分支自动跑测、构建并同步 `gh-pages`），本地也可随时执行 `npm run deploy` 一键更新线上版本。

## 核心特性

1. **殿堂级 36×46×16.8m 蒙特卡洛私人俱乐部 3D 空间**
   - 实时反射抛光黑金大理石地面（`MeshReflectorMaterial`）、手工波斯羊毛地毯、16.8 米雕花藻井穹顶与三盏帝国多层水晶吊灯。
   - 12 根科林斯凹槽天然大理石立柱、深色胡桃木护墙板与拉丝黄铜线条、西侧跃动暖光壁炉与真皮切斯特菲尔德沙发会客区、东侧背光琥珀酒廊吧台、北侧五扇挑高弧形落地窗（蒙特卡洛海港夜景）及双侧弧形旋转大理石楼梯。
   - 全程 **100% 程序化实时生成 PBR 纹理、高清扑克牌面、多面额陶瓷筹码与空间音效**，零外部静态资源依赖。

2. **第一人称坐姿沉浸交互（FPV）**
   - **掀起牌角偷看底牌**：默认底牌背面朝上平放于祖母绿麂皮绒桌面；鼠标移至底牌、按住 `Space` / `E` 键或点击 HUD `锁定` 按钮时，底牌近端以真实 3D 微分曲面弧度向上掀起，露出内侧清晰花色与点数，松开后自然平放。
   - **自由平滑环视与聚焦**：支持鼠标拖拽自由转头、`WASD` / 方向键转向、顶部快捷环视视角（`牌桌` / `左壁炉` / `右吧台` / `穹顶灯`）以及 `F` 键前倾聚焦桌面公共牌与底池。

3. **DeepSeek 大模型实时心理博弈与严格防作弊隔离**
   - 内置 8 位风格鲜明、外观各异的 VIP 牌手人设（GTO 量化算牌师、米兰松凶诈唬狂、伦敦紧凶绅士、巴黎读牌心理学大师、澳门追听牌豪客等）。
   - **结构级信息隔离**：每次请求仅向 DeepSeek 发送该 AI 自身两张底牌与牌桌合法公开历史，绝不泄露人类或其他未摊牌玩家底牌。
   - 赛后可在右侧 **「AI 心理复盘」** 抽屉中解锁查看每位 AI 在各条街的真实底牌与内心博弈推理（牌局进行中自动加密锁定防作弊）。

4. **100% 遵循 WSOP / TDA 国际标准无限注德州扑克规则**
   - 支持 `1 ~ 8` 名 AI（含 **2 人单挑桌 Heads-Up 庄家兼小盲特例**、6-Max 标准桌、9 人 Full Ring 满员桌）。
   - 完整四条街与烧牌（Burn Card）动画、TDA Rule 47 **不足额全下不重开加注权**、未跟注超额筹码自动退回、**主池与多重边池（Side Pots）精确拆分**、10 级成牌与踢脚牌比对（含 `A-2-3-4-5` 最小顺子）、平分奖池与 **奇数余筹（Odd Chip）庄家左侧顺时针优先分配**、以及国际标准河牌进攻方优先摊牌亮牌顺序。
