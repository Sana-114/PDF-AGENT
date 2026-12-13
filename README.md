# PaperPilot

在「跨论文对比」中打开[选题分析](docs/dispute-discovery-2026-12-13.md#选题分析)，输入方法名与实验条件，或从「查找分歧」带入主题。可以核对正文、作者的后续计划和参考文献，查看有原文依据的差异及建议验证的实验方案。分析在本地完成。

选题分析后可展开[核查研究假设](docs/dispute-discovery-2026-12-13.md#核查研究假设)。先核对将要发送的原句，再选择是否用模型寻找支持证据、反例和比较条件差异。点击结果可回到 PDF 原页。

2026-12-13 开发版新增[跨论文分歧发现](docs/dispute-discovery-2026-12-13.md)。在「跨论文对比」中选择 2 至 6 篇论文，点击「查找分歧」即可在本地比对原文、逐页核实差异，并带入两篇论文继续提问。模型补查需单独点击。

开发版（2026-12-12）改进了双栏长段落对照和连续翻页。问答和论文对比的“查看核对过程”可展开逐篇检索、条件差异与引用页码。[本轮验收记录](docs/reading-and-evidence-2026-12-12.md)列出样本、复测方法和适用范围。下面的正式材料仍为此前版本。

正式提交候选（2026-12-04）：[作品介绍与技术文档](docs/formal-submission-2026-12-04.md)第 6 节介绍参数统计口径与 BLEU 条件核对。[专项复测](docs/metric-review-2026-12-04.md)覆盖八份官方 PDF 全页、十一组指定值及页码。[视频发布说明](docs/formal-video-publishing-2026-12-04.md)含新增镜头的时间。以下为以往版本记录。


2026-11-11 材料精简：正式包现仅包含介绍 PDF、源码 ZIP、带字幕视频和一份提交说明。内部清单、校验日志和发布文案移出提交包，源码按运行／测试依赖筛选辅助脚本，不再附带旧录屏截图。业务功能未改变。

2026-11-10 正式材料整理：[作品介绍与技术文档](docs/formal-submission-2026-11-10.md)、[提交说明](docs/formal-submission-guide-2026-11-10.md)、[最新视频发布文案](docs/formal-video-publishing-2026-11-10.md)。中英对照已改为原文块定位并改善栏宽与字号；最新视频约 6 分 24 秒，含普通话配音与中文字幕。源码包从固定 Git 提交生成，排除密钥和运行数据。公网部署、平台上传和最终提交尚待完成。以下日期条目为历史记录，当前验收边界以 11 月 10 日文档为准。

2026-10-29 功能更新：[作者—年份引用双向导航](docs/author-year-navigation-2026-10-29.md)已完成三篇真实论文与一篇数字引用论文的浏览器验收。原 25 份观察到链接缺口的样本均能生成链接，不代表所有引用已逐条审校；后端 1,757、前端 51 项通过。本次代码更新未重制 10 月 27 日预提交材料和视频。

预提交材料更新（2026-10-27）：[作品介绍](docs/pre-submission-introduction-2026-10-27.md)与[填写及打包说明](docs/pre-submission-guide-2026-10-27.md)记录当前范围。10 月 26 日后端离线回归 1,746 项通过；数学关系校审 4 个样本、保存证据问答 2 个样本及 1 道新的 BGE + DeepSeek 浏览器问答分别留有记录。这些分母不能相加为论文准确率，也不代表官方 39 份 PDF 的所有功能已通过。预提交源码包含尚未提交的本地修复，公网服务与最终发布冻结待完成。

历史记录（2026-10-22）：新增删除清理 34 项、真实译文缓存故障与恢复 28 项、三组架构脚本实际出图及六组 CSV 字体回归，修复孤立切块、缓存错配／空篇导出、中文缺字及循环箭头问题。后端 1,689／前端 46、类型与规范通过；39 份引用样式审计观察到 25 份作者—年份结构化双向链接缺口，仍待修复。此次 LLM／BGE 0 次，不继承旧轮问答成绩为新候选通过，见[当轮验收与范围](docs/official-uncovered-acceptance-2026-10-22.md)。

PaperPilot 是一个以原文证据为核心的科研助手 Agent 系统。本仓库当前处于 `0.2.0` 开发阶段，已实现六大模块的基础流程，并开展真实 PDF、BGE 检索与 DeepSeek 问答验收。各模块已验证范围、剩余功能缺口与交付状态见 [当前验收进度](docs/acceptance-progress.md)；[2026-10-09 项目进度核对](docs/competition-progress-audit-2026-10-09.md) 保留为历史快照。

## 当前能力

- 首页默认进入带原文证据的文献问答，其他工具通过任务入口展开；
- 按“文献问答、文献库、查找论文、研究脉络、研究产出”五个工作区组织功能，区内二级标签按需展开；
- 保留原有 URL Hash 深链，引用图谱、综述、写作、翻译、数据可视化等链接可直接定位到对应工作台；
- 单篇或批量 PDF 上传，校验真实 PDF 内容和大小限制；
- 对明确团体署名和贡献分组的前置信息，将署名与跨页贡献名单分开存储；阅读器“署名与贡献”按角色折叠显示，可跳转各段原页并高亮，贡献分组不作为全局作者排名；旧解析缺项或来源不全会明确提示，不自动迁移正式库。专项范围见[阅读器验收](docs/official-grouped-reader-acceptance-2026-10-18.md)；
- 按完整题名、DOI 或 arXiv ID 检索 Semantic Scholar、arXiv 和 Crossref，并一键导入开放 PDF；
- 远程导入仅接受“来源 + 论文 ID”，由服务端重新解析可信 HTTPS 地址、校验跳转、大小和 PDF 文件头；
- 保存外部索引、DOI、arXiv ID、落地页、许可证和检索元数据，导入仍复用 SHA-256 去重；
- 从已解析 References 批量下钻被引论文，按 DOI/arXiv 精确标识或题名、作者、年份匹配候选；
- Web 端展示可解释匹配分，默认勾选可信开放论文并去重后批量下载入库；
- 支持持久化 arXiv 关键词/分类订阅，Celery Beat 默认每 6 小时自动获取最新论文；
- 结合订阅条件、本地文献题名和点赞历史计算相关性，并综合新鲜度与代码可用性排序；
- 从 arXiv 元数据提取 GitHub 链接，并可选调用 GitHub Repository Search 补充高置信代码仓库；
- 支持论文推荐点赞/踩，后续刷新时把正负反馈纳入个性化兴趣画像；
- 从本地 Document AST 的 References 建立库内有向引用图，每条边保留页码、原文和匹配理由；
- 联合入度与 PageRank 计算基石分，并标记基石、桥接、边缘衍生、外围和孤立论文；
- Web 端以交互 SVG 展示引用拓扑、关系置信度和节点指标，可从图谱直接打开原文；
- 从摘要、引言、结论和 Future Work 章节提取带页码/BBox 的综述证据；
- 按论文时间与局域引用关系整理研究脉络，生成经过证据 ID 白名单校验的领域综述；
- 将未来方向区分为“仍值得探索”和“可能已有进展”，后者同时提供较新论文证据供人工核验；
- 根据研究 idea 生成 Abstract、Introduction 与 Related Work 三段式论文框架；
- 写作论点只使用 Agent 已通过 Evidence ID 白名单验证的内容，并可跳回 PDF 原文；
- References 由实际命中证据的本地 Document/PaperSource 元数据重新构造，缺失字段不猜测；
- 支持中英文框架及一键复制 Markdown，书目展示来源与已核验字段；
- 提供独立学术翻译工作台，可粘贴中文摘要或最长 24000 字符的论文正文；
- 按空行保留段落结构，长文本按 40 段/12000 字符预算拆分模型请求并原序合并；
- 支持“源术语 = 目标术语”术语表，将指定译法作为受保护占位符强制恢复；
- 翻译前保护 LaTeX 公式、代码、数字、引用、URL 与 DOI，任一占位符丢失即拒绝结果；
- 返回模型、请求次数、段落数、术语应用记录和完整性核验报告，支持译文/中英对照复制；
- 支持把双向术语表持久保存到数据库，并在后续翻译中一键载入、更新或删除；
- 译文可原位人工修改并保存为历史译稿，支持“待审校/审校完成”状态和时间戳；
- 已审校译稿再次修改时自动退回待审校，避免旧审校状态覆盖新内容；
- 可重新载入历史译稿继续编辑，并导出保留原文、译文与审校元数据的 Markdown；
- 支持上传 UTF-8/GB18030 CSV/TSV，自动识别日期、数值、分类与空列并给出字段审计；
- 按数据形态自动选择折线图或柱状图，也可生成多指标三维雷达图；
- 支持显式选择 X/Y/分组字段，按类别计算分组均值，并生成样本标准差、SEM 或正态近似 95% CI 误差棒；
- 同步展示有效样本量、均值、样本标准差、最小值和最大值，样本不足时明确告警而不伪造误差；
- 图表缺失值保留为空缺，超长序列采用等距抽样并明确提示，不把缺失观测伪装成零；
- Figure Caption 直接由最值、首尾变化等可复核统计事实生成，不调用 LLM 推断因果；
- Web 端原生 SVG 图表、数据表预览、归一化说明、独立 SVG 下载及可复制的 300 DPI Matplotlib 脚本；
- 支持以 `组件 A -> 组件 B` 路径描述科研系统拓扑，自动合并重复节点与连接；
- 从同一规范化图生成 Mermaid、Graphviz DOT、TikZ 和 Matplotlib 四种可复制脚本；
- Web 端按拓扑层级自动布局 SVG 预览，循环关系保留并显式告警；
- 节点名称完全来自用户输入，各输出分别执行 HTML、DOT、LaTeX 与 Python 安全转义；
- 基于 SHA-256 的完全重复检测；
- Celery 后台解析和状态跟踪；
- 长文档按默认 25 页分批解析，页面分片与进度 manifest 原子落盘，失败后从最近完整批次恢复；
- PyMuPDF 版式感知解析，输出页码、文本块、字体、坐标、栏位和稳定阅读顺序；
- 按行级几何抽取标题、跨栏/跨页作者、机构、摘要和一/二/三级层级目录；
- 抽取有框矢量表格及图注引导的无框表格，并保守续接跨页表格，输出行、单元格、Markdown、分段页码与 BBox 锚点；
- 识别嵌入图片及图注约束的矢量图区域，合并密集小图网格，提取公式文本和保守规范化 LaTeX 候选；
- 逐条解析数字、字母 BibTeX 键及作者—年份式 References，保留页码、Block ID 和 BBox；数字/字母正文标记支持双向跳转且不伪造书目编号；
- 自动区分原生文本、扫描图像和混合 PDF，并对低文本页执行中英文 OCR；
- 从正文识别 arXiv ID/版本并生成紧凑语义指纹；
- 对同一 arXiv 或高相似标题文献生成版本提醒；
- 对版本候选输出正文重合度、页数/字符/结构节点变化、新增与移除标题，以及带页码和 Block ID 的可能修订段落；
- 版本提醒支持“保留库中版本”“用当前版本替换”和“两版并存”三种可审计处理动作；
- 自动把页面块切分为不跨页的检索 Chunk，保留章节、页码、块 ID 和 BBox；
- 将摘要、表格、图注、公式候选和参考文献建立为独立证据 Chunk，旧索引可按需自动升级；
- 中英混合 BM25 风格检索，可限定单篇文献或跨文献查询；
- 根据问题中的表格、公式、摘要或引用意图进行结构类型加权；
- 将每个证据 Chunk 写入 Qdrant `dense` / `sparse` 命名向量并用 RRF 融合召回；
- 将 Qdrant 结果与本地 BM25 再次进行 RRF 融合，向量服务异常时自动降级；
- 可切换 OpenAI-compatible Embedding 服务，接入 BGE-M3 等真实学习型语义向量；
- 可切换 Cohere-compatible 或 Hugging Face TEI Cross-Encoder 服务，对有限候选集重排并保留召回分数；
- 可选 `local-bge` Docker Profile，一条命令编排 BGE-M3、BGE Reranker、模型缓存和健康检查；
- Claim/Evidence 问答响应、证据门控、有效引用 ID 校验和执行轨迹；
- 持久化多轮问答会话、历史恢复与删除，可在创建会话时固定单篇或全库检索范围；
- 最近对话只用于消解“它”“第二个”等指代，每一轮事实仍重新检索 PDF，历史回答不会被当作证据；
- 问答界面通过 SSE 逐步呈现状态、回答片段、Claims、Evidence 和执行轨迹，并支持逐条 Claim 跳回原文；
- 支持选择 2–6 篇论文进行证据对比，每篇独立扩大候选池，再按跨页、章节和证据类型进行等额去重取样，避免长文档或重复段落垄断上下文；
- 跨论文 Claim 区分一致、差异、冲突、单来源和待确认；发布答案仅从通过 Evidence ID 白名单及数值原文核验的 Claim 重建，不直接展示模型自由总述；
- 以“对比维度 × 论文 × 原文证据”矩阵展示结论，并公开候选/入选数量、引用覆盖率、证据利用率和被拒声明原因；
- 对“某篇没有提到”的情况保守处理，不把信息缺失自动判定为观点冲突；
- 版本化离线 RAG 评测集，输出 Case Pass Rate、Evidence Recall、MRR、锚点有效率和 P50/P95 延迟；
- 内置 `search_evidence`、`get_document_outline`、`get_document_structure`、`get_document_table` Skills 和可扩展注册表；
- 可切换 LLM Provider：默认抽取式零密钥模式、OpenAI Responses API 或 DeepSeek Responses API；
- Web 端证据问答、正文/表格/公式/引用来源标签和相关度展示；
- 内置 PDF.js 阅读器，支持站内阅读、翻页、缩放、三级标题树导航和当前章节联动；
- 点击问答证据后按页码和 BBox 定位原文，高亮区域随阅读器缩放保持对齐；
- 正文编号引用与 References 条目双向无损跳转：记录点击来源、从条目一键返回正文，并可循环定位同一文献的上一处/下一处引用；
- 阅读器支持中英文划词/选段翻译，保留公式、代码、引用和数字，零密钥模式明确拒绝伪翻译；
- 中英对照按段落坐标和段内相对进度双向联动。双栏页可将指针移到正在阅读的栏再滚动，点击段落可直接定位。段内进度是几何估算，不能替代逐句对齐。
- 勾选“滚轮连翻”后，在任一侧页首或页尾停顿再向外滚动，即可前后翻页。向前返回时从上一页底部接读。默认关闭，翻到未缓存页面时会请求该页翻译。
- 支持整篇后台翻译、逐页原子缓存、实时进度展示和失败后的断点续跑；
- 整篇翻译完成后可导出按页、按 Block 对齐的双语 Markdown 或自包含 HTML，公式、代码和引用沿用已核验译文且不再二次改写；
- 文献列表、原文访问、结构化结果读取、重解析和删除；
- Web 端展示长文档已处理页数、百分比和断点可恢复状态；
- Docker Compose 编排 PostgreSQL、Redis、Qdrant、MinIO、API、Worker 和 Web。

> 当前版本的语义指纹用于候选预警，不等于最终语义去重模型。当前 OCR 使用 Tesseract 中英文基线，并提供图注引导的有框表格和图区域恢复；复杂合并单元格、旋转表格，以及既无续表标记也无重复表头的跨页表格仍待专用适配器。默认 Embedding 仍是零密钥的确定性 Hash-Ngram 工程基线；真实语义向量和 Cross-Encoder 已提供兼容接口及可选本地编排，但普通启动不会下载模型权重。公式节点是带位置锚点的文本候选，并非可靠的 LaTeX 反演；Docling/GROBID 尚未接入。

导出的 Matplotlib 脚本在本地执行时需 Python ≥3.10，并安装 `backend/requirements-plotting.txt`；中文需可用的系统字体，例如 Microsoft YaHei 或 Noto Sans CJK SC。该可选依赖不加入后端镜像。DOT、TikZ、Mermaid 的实际渲染分别需要 Graphviz、带 ctex 的 XeLaTeX 和 Mermaid 工具；生成脚本不等于这些编译器均已验收。

## 目录结构

```text
backend/
  app/api/          FastAPI 路由
  app/core/         配置和数据库
  app/models/       SQLAlchemy 模型
  app/agent/        Agent Harness、内置 Skills 和注册表
  app/llm/          LLM Provider 接口及实现
  app/parsers/      可替换的解析器接口
  app/services/     存储与内容指纹
  app/workers/      Celery 任务
  tests/            后端测试
frontend/
  app/              Next.js 页面与样式
  lib/              API 客户端和类型
docs/               架构与后续设计
scripts/            本地开发脚本
```

## 快速启动

要求：Docker Desktop 和 Docker Compose。

推荐使用仓库内的运行模式脚本。轻量模式不会启动或下载 BGE 模型，适合首次体验、低内存电脑和功能演示：

```powershell
.\scripts\start.ps1 -Mode lite
```

标准模式会启动 BGE-M3 Embedding 与 BGE Reranker；CPU 是默认推理后端，具备 NVIDIA Container Toolkit 的机器可选择 GPU：

```powershell
.\scripts\start.ps1 -Mode standard
.\scripts\start.ps1 -Mode standard -Gpu
```

脚本会在缺失时由模板创建 `.env`/`.env.bge`，检查 Docker、端口、可用内存、LLM 配置和所选 TEI 镜像，并等待前端、后端、Worker 与检索服务全部健康。重复启动且代码未改变时可添加 `-NoBuild`；该参数只跳过本项目镜像构建，首次使用的外部 TEI 镜像和模型权重仍需下载。

查看状态或停止服务：

```powershell
.\scripts\status.ps1 -Mode lite
.\scripts\status.ps1 -Mode standard
.\scripts\stop.ps1
```

停止脚本默认保留容器、数据库、PDF、向量数据和模型缓存；确需删除容器与网络时使用 `-RemoveContainers`，命名卷仍会保留。也可直接运行 `docker compose up --build -d` 使用基础生产编排。

启动后访问（实际前端端口以脚本输出和 `.env` 为准）：

- Web：http://localhost:3000
- API 文档：http://localhost:8000/docs
- Qdrant：http://localhost:6333/dashboard
- MinIO Console：http://localhost:9001

默认 Compose 使用生产镜像运行前后端。前端在镜像构建期执行 `next build`，运行容器只启动 Next.js standalone 服务；Backend 使用固定 Worker 数量运行 Uvicorn，Backend、Celery Worker 与 Beat 均不挂载源码。修改源码后需要重新执行 `docker compose up --build -d`。

底层诊断也可单独运行；若 `.env` 将前端端口改为 3200，请同步传入参数：

```powershell
.\scripts\check_runtime.ps1 -FrontendPort 3200
```

标准 BGE 模式增加运行模式与 Provider 严格检查：

```powershell
.\scripts\check_runtime.ps1 -FrontendPort 3200 -Mode standard
```

需要前端热更新时，显式叠加开发配置：

```powershell
.\scripts\dev.ps1
```

开发配置会为 Backend、Worker、Beat 挂载 `backend/`，为前端挂载 `frontend/`，并分别运行 `uvicorn --reload` 与 `next dev`；不建议用于比赛演示或长期在线部署。

若 Windows 将 `3000`、`6333`、`6334` 或 `6379` 纳入系统保留端口范围，可在 `.env` 中设置
`FRONTEND_HOST_PORT`、`QDRANT_HTTP_PORT`、`QDRANT_GRPC_PORT` 和 `REDIS_HOST_PORT`
改用其他宿主机端口；同时更新 `FRONTEND_ORIGIN` 以及供本机工具使用的 `QDRANT_URL`、
`REDIS_URL`。若 API 地址也发生变化，还需设置构建期变量 `NEXT_PUBLIC_API_BASE_URL` 并重新构建前端镜像。容器之间仍使用原始服务端口，无需修改后端连接地址。

开发环境中的 MinIO 默认密码只用于本地启动，上线前必须修改。

Docker 镜像已经安装 `eng` 和 `chi_sim` Tesseract 语言数据。默认使用 `chi_sim+eng`，避免中文大字号标题被英文模型优先误判；可通过 `OCR_LANGUAGES` 覆盖。非 Docker 启动时，需要自行安装对应语言包并设置 `OCR_TESSDATA`；原生文本 PDF 不依赖 OCR 环境。

解析任务默认每完成 25 页就在 `PARSED_DIR` 写入一个独立页面分片，并原子更新 manifest。可通过 `PARSE_BATCH_PAGES` 调整批次大小；批次越小，故障后重跑页数越少，但磁盘写入次数越多。最终 AST、Chunk 和向量索引提交成功后，临时检查点会自动清理。

Docker Compose 默认启用 Qdrant 混合检索。本地无 Docker 启动默认保持 `VECTOR_SEARCH_ENABLED=false`，使用 BM25；如已有 Qdrant，可在 `.env` 中开启：

```dotenv
VECTOR_SEARCH_ENABLED=true
QDRANT_URL=http://localhost:6333
EMBEDDING_PROVIDER=hash
EMBEDDING_DIMENSIONS=384
```

向量索引以 Chunk UUID 为 Point ID，Payload 保存文献、页码、BBox、节点类型和原文。上传、重解析、删除以及首次查询旧文献时都会自动同步索引。
Compose 固定 Qdrant Server `v1.19.1`，Python 客户端固定 `1.19.0`，避免 `latest` 漂移造成 API 兼容问题。

### 真实语义 Embedding 配置

若已有实现 OpenAI-compatible `POST /v1/embeddings` 的本地或远程推理服务，可在 `.env` 中切换到 BGE-M3 等学习型模型：

```dotenv
EMBEDDING_PROVIDER=openai-compatible
EMBEDDING_MODEL=BAAI/bge-m3
EMBEDDING_DIMENSIONS=1024
EMBEDDING_BASE_URL=http://host.docker.internal:8001/v1
EMBEDDING_API_KEY=
EMBEDDING_TIMEOUT_SECONDS=60
EMBEDDING_BATCH_SIZE=32
```

`EMBEDDING_DIMENSIONS` 必须与服务实际返回维度一致，`EMBEDDING_BATCH_SIZE` 不得超过推理服务的客户端批量上限（本地 TEI 默认均为 32）。模型响应会校验数量、顺序、维度和有限数值；服务不可用时查询自动降级到 BM25。不同模型使用独立的 Qdrant Collection 命名空间，首次查询会补建该模型的索引，不会把不同维度的向量写入同一集合。直接运行后端而不是 Docker 时，应把 `host.docker.internal` 改成推理服务的实际地址（本机通常为 `localhost`）。

### Cross-Encoder 重排序配置

若推理服务实现 Cohere-compatible `POST /v1/rerank`，可对 BM25 或混合召回后的有限候选集启用 BGE Reranker：

```dotenv
RERANKER_PROVIDER=cohere-compatible
RERANKER_MODEL=BAAI/bge-reranker-v2-m3
RERANKER_BASE_URL=http://host.docker.internal:8002/v1
RERANKER_API_KEY=
RERANKER_CANDIDATE_K=12
RERANKER_RETRIEVAL_WEIGHT=0.25
```

重排分数占最终分数的 75%，第一阶段召回分数占 25%，避免重排器完全覆盖强精确匹配。API 会校验返回索引、重复项和有限数值；重排服务异常时保留原候选顺序，问答仍可继续。默认 `RERANKER_PROVIDER=none`，因此初次启动不下载模型、不需要密钥。

### 一键启用本地 BGE

仓库提供可选的 Hugging Face Text Embeddings Inference（TEI）编排。默认快速启动不会创建模型容器；只有显式指定 `local-bge` Profile 才会下载 BGE-M3 与 BGE Reranker 权重：

```powershell
Copy-Item .env.bge.example .env.bge
docker compose --env-file .env.bge --profile local-bge up --build -d
docker compose --env-file .env.bge --profile local-bge ps
```

CPU 是默认模式，首次启动需要下载并缓存两个模型，耗时取决于网络和磁盘。若 Docker Desktop 已配置 NVIDIA GPU，可叠加 GPU Override：

```powershell
docker compose -f docker-compose.yml -f docker-compose.bge-gpu.yml `
  --env-file .env.bge --profile local-bge up --build -d
```

容器健康后运行端到端烟雾检查，验证 1024 维 Embedding 和中文重排结果：

```powershell
docker compose --env-file .env.bge exec backend python scripts/check_bge_services.py `
  --embedding-url http://bge-embedding --reranker-url http://bge-reranker
```

模型保存在 `bge_embedding_cache` 与 `bge_reranker_cache` 命名卷中，重启无需重复下载。`HF_TOKEN` 对这两个公开模型不是必需的；如需配置，只写入被 Git 忽略的 `.env.bge`。详细排障和资源说明见 [`docs/local-bge.md`](docs/local-bge.md)。

### 公网比赛演示部署

公网部署使用独立的生产 Override，只发布 Caddy 的 80/443，数据库、Redis、Qdrant、MinIO、Backend、Frontend 与 BGE 均留在 Docker 内部网络。复制生产环境模板并在服务器本地填写域名、随机密码、新的 LLM Key 与评审账号密码哈希：

```bash
cp .env.production.example .env.production
chmod 600 .env.production
cp .env.bge.example .env.bge
```

Linux 服务器可通过一个入口启动、检查或停止 Lite、标准 CPU、标准 GPU 三种部署：

```bash
./scripts/deploy.sh lite start
./scripts/deploy.sh standard start
./scripts/deploy.sh standard-gpu start

./scripts/deploy.sh lite status
./scripts/deploy.sh lite stop
```

脚本会拒绝示例域名、`CHANGE_ME` 密码、不匹配的 HTTPS 地址、无效评审密码哈希和缺失的 DeepSeek Key，并在启动前执行 Compose 合并校验。Caddy 自动申请/续期证书，并以加密后的共享评审账号保护整个站点；该边缘账号是比赛演示门禁，不等同于应用级多用户所有权。完整服务器准备、DNS、安全组、更新与备份说明见 [公网部署指南](docs/public-deployment.md)。

## LLM 配置

默认配置不需要任何 API Key：

```dotenv
LLM_PROVIDER=mock
```

该模式只抽取并展示检索到的原文，不会补写缺失事实。若需生成式归纳，在根目录 `.env` 中配置：

```dotenv
LLM_PROVIDER=openai
LLM_MODEL=<可用的模型 ID>
LLM_API_KEY=<仅保存在本地的 API Key>
LLM_BASE_URL=https://api.openai.com/v1
```

适配器使用 Responses API 的 Structured Outputs，并在返回前剔除不存在的证据 ID。请勿把 `.env` 或密钥提交到 Git；仓库只保留 `.env.example`。

DeepSeek `deepseek-flash` 使用同一套受证据约束的问答和学术翻译链路。官方接口原生兼容 Responses API，但其 JSON Schema 参数没有声明 OpenAI 专用的 `strict` 字段，因此使用独立 Provider 适配层：

```dotenv
LLM_PROVIDER=deepseek
LLM_MODEL=deepseek-flash
LLM_API_KEY=<仅保存在本地的 DeepSeek API Key>
LLM_BASE_URL=https://api.deepseek.com
LLM_TIMEOUT_SECONDS=60
```

修改 `.env` 后必须重建或重新创建 Backend/Worker 容器，才能载入新的环境变量：

```powershell
docker compose up -d --force-recreate backend worker
```

`GET /api/v1/agent/status` 只报告配置是否加载；实际连通性应再通过一次短文本翻译或基于已入库论文的问答验证。DeepSeek 适配器默认关闭思考模式，以降低短问答和逐段翻译的延迟；RAG 的证据 ID 白名单、低分门控及失败时抽取式降级保持不变。

同一 Provider 也用于阅读器划词翻译。翻译请求使用独立的结构化输出约束，要求只翻译用户选中的原文并保留公式、代码、引用标记、模型名称、数字和段落结构。默认 `mock`/抽取式模式没有可靠的翻译能力，接口会返回可解释的 `503`，不会把原文或模板文本冒充译文。

双语阅读按当前页懒加载翻译，后端从 Document AST 提取有界文本块并要求模型按 `block_id` 一一返回。漏段、重复 ID、未知 ID 或空译文会被拒绝，避免中英段落错位；页级结果同时写入服务端持久缓存。超长页面最多提交 80 个文本块或 24000 个字符，并显式标记截断状态。

“整篇”翻译由 Celery 后台逐页执行，每页译文独立原子落盘，manifest 保存源文件指纹、Provider/模型签名、目标语言、完成页和错误状态。任务失败后再次启动会跳过已经完成的页面；源 PDF 或翻译模型发生变化时旧缓存自动失效。删除文献时对应译文缓存也会一并清理。

## 在线论文检索、追踪与导入

首页可直接输入论文完整题名、DOI 或 arXiv ID。题名检索优先使用 Semantic Scholar，无结果或请求失败时再使用 arXiv 题名检索，最后由 Crossref 提供元数据兜底；DOI 在需要时回退到 Crossref，arXiv ID 使用官方 API 精确查询。三个元数据接口在基础模式下均无需密钥；如配置 `SEMANTIC_SCHOLAR_API_KEY` 可获得更稳定的调用额度，`SCHOLARLY_CONTACT_EMAIL` 用于标识 Crossref polite 请求。外部限流与失败会保留为告警，不会把其他版本或不相关论文当作精确匹配。

一键导入不会接受浏览器传来的任意下载 URL。API 根据 `source` 和 `source_id` 重新查询来源，并仅允许 `SCHOLARLY_PDF_HOSTS` 中的 HTTPS 域名；下载时再次校验重定向链、文件大小和 `%PDF-` 文件头。默认白名单只包含 arXiv 与 Semantic Scholar PDF 域名，部署者可通过环境变量谨慎扩展。只有开放 PDF 可安全解析时按钮才可用，Crossref 兜底结果可能仅展示元数据。

文献解析完成后，可在文献卡片点击“下钻引用”。系统默认分析前 12 条 References，每次最多支持 20 条，并把公共 API 并发限制为 2。DOI 和 arXiv ID 使用精确匹配；普通条目按候选题名词覆盖率、作者姓氏和年份给出可解释分数，默认阈值为 `0.55`。只有达到阈值且具有可信开放 PDF 的首选项会自动勾选，用户仍可检查候选后再批量入库。可通过 `REFERENCE_DISCOVERY_CONCURRENCY` 与 `REFERENCE_MATCH_THRESHOLD` 调整并发和阈值。

“研究动态追踪”支持 arXiv 关键词、分类或两者组合订阅。查询按 `submittedDate` 降序获取最新条目，Celery Beat 默认每 360 分钟触发一次后台刷新；多个订阅之间默认等待 3 秒，遵守 arXiv 对连续 API 请求的友好调用建议。相关参数为 `ARXIV_REFRESH_INTERVAL_MINUTES` 和 `ARXIV_REQUEST_DELAY_SECONDS`。

推荐排序会记录实际向量来源。如果语义向量服务请求失败，系统仍可使用词项哈希给出降级排序，但会在推荐理由、API 的 `ranking_provider`／`ranking_warning` 和任务结果中明确标注，不将这次结果称为 BGE 语义推荐。旧记录没有来源审计字段时返回空值，不补造历史运行方式。

推荐分由本地文献兴趣相关度、发布时间新鲜度和 GitHub 代码加分组成。相关度复用当前 Embedding Provider：配置 BGE-M3 时使用真实语义向量，服务失败时安全降级到 Hash-Ngram。点赞论文加入正向画像，点踩论文形成负向惩罚，因此反馈会影响下一次刷新。

系统优先使用摘要或 arXiv comment 中作者直接给出的 GitHub URL；如果没有直接链接，默认最多为每次刷新前 3 篇论文调用 GitHub Repository Search，并要求题名至少 60% 的词项重合。公共搜索存在更严格的速率限制，长期在线部署建议把只具备公共仓库读取能力的 Token 写入未提交的 `GITHUB_TOKEN`；也可设置 `GITHUB_CODE_SEARCH_ENABLED=false`，只保留直接链接识别。搜索补充结果表示高相关实现仓库，不宣称一定是作者官方代码。

## 局域引用图谱

“局域引用图谱”只分析当前文献库中已经完成解析的论文。系统先从每篇论文的 References 读取结构化条目，优先按 arXiv ID 精确匹配库内文献，再按规范化题名、词项覆盖率和文本相似度建立高置信有向边。它不会让 LLM 猜测引用关系；每条边都返回参考文献 ID、标签、所在页码、原文、匹配分和理由，便于评审复核。

图谱对有向边执行 PageRank，并将归一化 PageRank 与库内入度组合为“基石分”。得分最高且确实被库内论文引用的节点标记为基石论文；同时具有入边和出边的是桥接论文，只有出边的是边缘衍生论文，没有任何关系的是孤立节点。该分类只代表用户当前导入语料形成的局部拓扑，不等同于全领域引用影响力。

“自动综述与前沿探索”复用同一局域图谱，并从 Document AST 的摘要、引言、讨论、结论、限制和 Future Work 区域抽取原文证据。配置生成式 LLM 时，模型只能引用本次生成的 `R1...Rn` 证据 ID，服务端会丢弃不存在的引用；未配置 LLM 时使用抽取式 Provider，仍可完整演示论文时间线和 Future Work 证据。

系统不会仅凭文本相似就宣称旧方向已经解决。只有本地较新论文与原方向具有较高概念覆盖率，并在存在时叠加“新论文引用旧论文”的图关系，才标记为“可能已有进展”；界面保留原方向和后续进展两侧证据，要求用户最终确认。没有足够后续证据的方向保留为“仍值得探索”。

## 无幻觉写作框架

“写作台”接收用户给定的研究 idea，在选定的已解析文献中执行证据检索，并生成 Abstract、Introduction 和 Related Work 三段式框架。生成内容中的事实论点来自 Agent Harness 已验证的 Claim/Evidence；默认抽取式 Provider 也能输出证据框架，配置生成式 LLM 后则可提高表达连贯性。

模型输出的任何书目文本都不会直接进入最终 References。系统只收集本次证据实际涉及的本地论文，再从 Document 与 PaperSource 中读取题名、作者、年份、Venue、DOI、arXiv ID 和来源链接，按现有字段格式化为 `[P1]...`。缺失的作者或年份会产生警告并留空，不会补造；界面可显示每条书目经过核验的字段及其证据页码，并导出 Markdown 草稿。

## 学术翻译审校工作区

翻译工作台允许把常用双向术语表保存为数据库记录，在后续摘要或正文翻译中一键载入。模型译文不会直接标记为完成：初始状态为“待人工审校”，用户可原位修改、保存历史译稿并显式标记“审校完成”。审校后的文本一旦再次修改，状态会自动退回草稿并清除旧审校时间，避免未复核内容继承旧结论。

历史译稿保留源文、当前译文、语言方向、文本类型、术语库关联以及生成 Provider/模型。术语库删除后译稿继续保留，关联安全置空；Markdown 导出包含双语正文与审校元数据，可直接进入后续写作流程。

## 不使用 Docker 的本地启动

后端默认使用 SQLite，并以内联模式运行 Celery 任务，因此无需先启动 Redis：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements-dev.txt
Set-Location backend
uvicorn app.main:app --reload
```

另开终端启动前端：

```powershell
Set-Location frontend
npm install
npm run dev
```

## API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/v1/health` | 服务健康检查 |
| GET | `/api/v1/discovery/papers?q=...` | 按题名、DOI 或 arXiv ID 检索论文 |
| POST | `/api/v1/discovery/import` | 从可信开放来源下载、去重并创建解析任务 |
| POST | `/api/v1/discovery/references/resolve` | 批量识别 References 中的被引论文及候选匹配分 |
| POST | `/api/v1/recommendations/subscriptions` | 创建 arXiv 关键词/分类追踪并提交首次刷新 |
| GET | `/api/v1/recommendations/subscriptions` | 查看订阅、最近刷新时间和错误状态 |
| POST | `/api/v1/recommendations/subscriptions/{id}/refresh` | 手动提交订阅刷新任务 |
| DELETE | `/api/v1/recommendations/subscriptions/{id}` | 删除订阅及其推荐记录 |
| GET | `/api/v1/recommendations` | 按综合推荐分读取最新论文 |
| POST | `/api/v1/recommendations/{id}/feedback` | 保存喜欢、不感兴趣或中性反馈 |
| POST | `/api/v1/citation-graph` | 从选定或全部已解析文献构建可解释的局域引用图谱 |
| POST | `/api/v1/reviews/generate` | 生成证据约束综述、论文时间线与 Future Work 状态 |
| POST | `/api/v1/writing/outline` | 根据 idea 生成证据框架与真实本地 References |
| POST | `/api/v1/writing/translate` | 生成受公式、引用、数字和术语保护的学术译文 |
| GET/POST | `/api/v1/writing/glossaries` | 列出或创建持久化翻译术语库 |
| PUT/DELETE | `/api/v1/writing/glossaries/{id}` | 更新或删除翻译术语库 |
| GET/POST | `/api/v1/writing/drafts` | 列出或保存人工审校译稿 |
| PATCH/DELETE | `/api/v1/writing/drafts/{id}` | 修改审校状态、译文或删除译稿 |
| POST | `/api/v1/documents` | 上传 PDF，字段名为 `file` |
| GET | `/api/v1/documents` | 文献列表 |
| GET | `/api/v1/documents/{id}` | 文献详情 |
| GET | `/api/v1/documents/{id}/duplicates/diff` | 比较当前文件与关联版本的结构和正文修订证据 |
| POST | `/api/v1/documents/{id}/duplicates/resolve` | 处理相似版本：保留现有、替换现有或两版并存 |
| GET | `/api/v1/documents/{id}/progress` | 已完成页数、百分比和断点恢复状态 |
| GET | `/api/v1/documents/{id}/file` | 原始 PDF |
| GET | `/api/v1/documents/{id}/content` | Document AST |
| GET | `/api/v1/documents/{id}/outline` | 轻量级一/二/三级标题树与跳转锚点 |
| GET | `/api/v1/documents/{id}/references` | 参考文献条目、正文引用位置与 BBox 锚点 |
| POST | `/api/v1/documents/{id}/translations/pages/{page}` | 当前页段落对齐翻译，用于双语阅读 |
| POST | `/api/v1/documents/{id}/translations` | 创建或续跑整篇后台翻译任务 |
| GET | `/api/v1/documents/{id}/translations/{language}` | 查询整篇翻译进度与错误状态 |
| GET | `/api/v1/documents/{id}/translations/{language}/pages/{page}` | 读取已持久化的页级译文 |
| GET | `/api/v1/documents/{id}/translations/{language}/export` | 以 Markdown/HTML 导出完成的整篇译文 |
| POST | `/api/v1/documents/{id}/reparse` | 重新解析 |
| DELETE | `/api/v1/documents/{id}` | 删除文献及本地文件 |
| GET | `/api/v1/agent/status` | 当前 Provider、模型和 Skills 状态 |
| GET | `/api/v1/agent/skills` | 可供 Harness 调用的 Skill 清单与输入 Schema |
| POST | `/api/v1/agent/ask` | 文献问答，返回 Claim、Evidence 和执行轨迹 |
| POST | `/api/v1/agent/compare` | 对 2–6 篇论文执行均衡检索、来源感知对比与保守冲突识别 |
| GET/POST | `/api/v1/agent/conversations` | 列出历史会话或创建固定文献范围的多轮会话 |
| GET/DELETE | `/api/v1/agent/conversations/{id}` | 恢复或删除会话及其全部消息 |
| POST | `/api/v1/agent/conversations/{id}/messages` | 提交一轮问题并持久化问答与引用 |
| POST | `/api/v1/agent/conversations/{id}/stream` | 以 SSE 返回状态、回答片段、Claims、Evidence、Trace 和最终消息 |
| POST | `/api/v1/agent/translate` | 中英学术选段翻译，需配置生成式 LLM |

`GET /documents/{id}/content` 返回 `schema_version=0.2.0` 的 Document AST。除逐页 `blocks` 外，顶层包含 `authors`、`affiliations`、`abstract`、`outline`、`tables`、`figures`、`formulas`、`references` 和 `appendices`；所有可跳转节点均保留页码、块 ID 或 BBox。

问答示例：

```json
{
  "question": "论文使用了哪些训练超参数？",
  "document_ids": ["<document-id>"],
  "top_k": 6
}
```

首页“与文献连续对话”区域使用会话接口。SSE 会先返回检索状态，再在完成一次受结构化输出约束的 Provider 调用后渐进发送回答片段和引用；这能改善界面反馈，但当前不是上游模型逐 Token 直传。会话及每轮 Claims、Evidence、Trace 均保存在数据库，刷新页面后可恢复。完整验收见 [多轮问答与 SSE 验收](docs/multiturn-streaming-qa-acceptance-2026-09-18.md)。

## 测试和静态检查

```powershell
Set-Location backend
python -m pytest
ruff check app tests scripts

Set-Location ..\frontend
npm run typecheck
npm run build
```

### RAG 检索评测

评测器不调用 LLM，分别验证词法基线和当前配置的混合检索链路。已有中文测试论文可直接运行：

```powershell
docker compose exec backend python scripts/evaluate_retrieval.py `
  evals/local_chinese_thesis.json `
  --retriever configured `
  --output /tmp/local-rag-configured.json `
  --summary-only `
  --strict
```

`backend/evals/attention_v1.json` 覆盖 Adam 超参数、训练 GPU 和 BLEU 分数；将比赛指定的 `1706.03762v1.pdf` 入库后即可执行。缺失文献会被明确计为失败，不会静默跳过。评测定义和扩展格式见 [docs/rag-evaluation.md](docs/rag-evaluation.md)。

### PDF 回归语料

公开测试文件不提交到 Git。网络可用时，在根目录运行以下命令下载固定版本的 Transformer v1/v7、BERT、GPT-1/2/3、RAG、ViT、ResNet、DDPM、Scikit-learn、Nucleotide Transformer 和 541 页的 Understanding Deep Learning：

```powershell
.\scripts\fetch_pdf_corpus.ps1
# 需要显式代理时：
.\scripts\fetch_pdf_corpus.ps1 -Proxy http://127.0.0.1:7890
# 只下载本轮需要的 Transformer 两个版本：
.\scripts\fetch_pdf_corpus.ps1 -PaperIds transformer-v1,transformer-v7
# 只下载 6 篇跨出版商泛化样本：
.\scripts\fetch_pdf_corpus.ps1 -PaperIds gpt3-v4,vit-v2,resnet-cvpr-2016,ddpm-neurips-2020,scikit-learn-jmlr-2011,nucleotide-transformer-nature-2025
# 只补齐本轮比赛场景验收样本：
.\scripts\fetch_pdf_corpus.ps1 -PaperIds bert-v2,gpt1-openai-2018,gpt2-openai-2019,understanding-deep-learning-2026
```

语料默认保存在 `output/pdf/regression-corpus/`。若已有一篇真实 PDF，可在 backend 容器内派生无文本层扫描版和精确 541 页压力版：

```powershell
docker compose exec backend python scripts/build_pdf_fixtures.py `
  /app/data/uploads/<source.pdf> /tmp/regression-corpus
```

只构造比赛命名方式的 15 页 Transformer 扫描替代样本，可执行：

```powershell
docker compose exec backend python scripts/build_pdf_fixtures.py `
  /app/tmp/stage40/1706.03762v1.pdf `
  /app/tmp/stage40 `
  --scan-pages 15 `
  --scan-filename 1706.03762v1_img.pdf `
  --only scan
```

构造精确 541 页的真实版式压力样本并验证中断恢复：

```powershell
docker compose exec backend python scripts/build_pdf_fixtures.py `
  /app/tmp/stage41/1706.03762v1.pdf `
  /app/tmp/stage41 `
  --long-pages 541 `
  --long-filename transformer_long_541p.pdf `
  --only long

docker compose exec backend python scripts/evaluate_long_document.py `
  /app/tmp/stage41/transformer_long_541p.pdf `
  --batch-pages 25 `
  --interrupt-after-pages 50 `
  --expected-pages 541 `
  --strict
```

执行完整解析并输出机器可读报告：

```powershell
docker compose exec backend python scripts/evaluate_pdf_corpus.py `
  /tmp/regression-corpus `
  --manifest /tmp/pdf-regression-corpus.json `
  --output /tmp/regression-corpus/report.json `
  --batch-pages 25 `
  --strict
```

验收清单位于 `docs/pdf-regression-corpus.json`，覆盖页数、文本层、OCR 输出量、标题、结构节点、内容金标、坐标锚点、耗时和 Python 峰值内存。下载 URL 均固定到论文版本，已登记的文件还会执行 SHA-256 校验；二进制 PDF 和动态报告由 `.gitignore` 排除。2026-09-21 的 6 篇跨出版商样本、标题解析修复、结构指标与已知边界见 [跨出版商 PDF 语料验收](docs/diverse-pdf-corpus-acceptance-2026-09-21.md)；作者/机构、References、矢量图和图块分组的后续内容级验收见 [第 60 阶段验收](docs/academic-metadata-layout-acceptance-2026-09-23.md)。

真实 541 页教材、BERT 与 GPT-1/2/3 的固定哈希、解析金标和六篇论文的逐页证据检索结果见 [第 62 阶段真实 PDF 验收](docs/real-competition-pdf-acceptance-2026-09-26.md)。本轮新增的 `backend/scripts/evaluate_competition_pdf_rag.py` 可直接对本地已下载语料执行离线门禁；它不调用 LLM。

复现比赛指定的“先上传 v7、再上传 v1”版本判定，可在后端环境执行：

```powershell
Push-Location backend
python scripts/evaluate_version_pair.py `
  ..\output\pdf\regression-corpus\1706.03762v7.pdf `
  ..\output\pdf\regression-corpus\1706.03762v1.pdf `
  --batch-pages 5 `
  --strict
Pop-Location
```

2026-09-13 的官方样本实测、文件哈希、解析指标、重复分数和已修复问题见 [Transformer 官方版本样本验收](docs/official-transformer-acceptance-2026-09-13.md)。

同日使用官方 v1 内容构造的无文本层扫描替代样本、OCR 指标和当前多模态边界见 [扫描 PDF OCR 验收](docs/scanned-pdf-ocr-acceptance-2026-09-13.md)。

541 页真实版式压力样本的生成优化、中断恢复、内存和完整结构指标见 [长文档验收](docs/long-document-acceptance-2026-09-14.md)。

扫描页现在会在识别到 `Table N / 表 N` 或 `Figure N / 图 N` 图注后执行轻量栅格版式恢复：有框表格可输出行列、单元格 OCR、Markdown 和坐标，图表可输出图注关联的裁剪区域。真实扫描替代样本与误检边界见 [扫描表格与图区域验收](docs/scanned-layout-recovery-2026-09-15.md)。

阅读器的精确引用来源选择、正文返回、同标签引用循环和同步滚动开关见 [阅读器导航验收](docs/reader-navigation-2026-09-15.md)。

Transformer v1 的 Table 1/2 无框表格恢复、表格去重和公式 LaTeX 候选指标见 [无框表格与公式候选验收](docs/borderless-table-formula-acceptance-2026-09-16.md)。

两页有框表格在续页无图注时的保守续接、重复表头去重和页级 RAG 锚点见 [跨页表格续接验收](docs/cross-page-table-acceptance-2026-09-17.md)。

### 系统级 E2E 验收

已下载 Transformer v1/v7 后，可从仓库根目录运行一条命令验收真实部署链路：

```powershell
.\scripts\run_system_e2e.ps1
# 调试时保留本轮创建的两条文献：
.\scripts\run_system_e2e.ps1 -KeepDocuments
```

脚本会自动选择未被 Windows 保留的前端端口，启动 Qdrant、Backend、Celery Worker 与 Frontend，执行“先 v7、后 v1”的上传解析流程，再检查 Document AST、目录、引用双向数据、PDF Range 响应、语义重复提醒和版本差异。若本机存在 Microsoft Edge，还会以无头模式确认页面 DOM 中出现本轮随机 arXiv ID，并保存 1440×1200 截图。默认在结束时删除本轮文献；机器报告和截图位于 `backend/tmp/e2e/`，不会提交到 Git。

2026-09-16 的完整 15 项服务检查、2 项浏览器检查与实测指标见 [系统级 E2E 验收](docs/system-e2e-acceptance-2026-09-16.md)。

### DeepSeek 抗幻觉 RAG 验收

配置 `LLM_PROVIDER=deepseek`、`LLM_MODEL=deepseek-flash` 和本地 `LLM_API_KEY` 后，可对公开 Transformer v1 执行上传、解析、检索、生成、引用与拒答的一键严格验收：

```powershell
.\scripts\run_grounded_rag_e2e.ps1
```

脚本默认使用可重复的 BM25 基线；`-Retriever configured` 会改用当前 Qdrant/Embedding/Reranker 链。报告写入 `backend/tmp/grounded-rag/`，不会提交 PDF、运行时答案或密钥。2026-09-17 的 5/5 DeepSeek 实测、v1/v7 BLEU 金标准修正和安全边界见 [DeepSeek 抗幻觉 RAG 验收](docs/deepseek-grounded-rag-acceptance-2026-09-17.md)。

需要同时启用本地 BGE-M3、Qdrant、BGE Reranker 与 DeepSeek 时运行：

```powershell
.\scripts\run_grounded_rag_e2e.ps1 `
  -Retriever configured `
  -LocalBge `
  -Gpu
```

脚本会叠加 `.env` 与 `.env.bge`、真实探测两个 BGE 服务、显式重建当前公开论文索引，并要求每条返回证据经过 `reranked`。重排标记只能证明重排执行，不能排除向量召回失败后使用 BM25 候选；完整链路还需核查第一阶段召回来源。2026-09-18 的 Top-1、延迟、110 个 Point 索引核对和 5/5 DeepSeek 实测见 [BGE + DeepSeek 完整 RAG 验收](docs/bge-deepseek-grounded-acceptance-2026-09-18.md)。

跨论文对比现采用扩大候选池后的逐文献多样化取样，并在服务端重建最终答案；数值门禁、未知 Evidence ID 拒绝、结论—论文—原文矩阵及 ResNet/ViT/DDPM 三篇真实解析语料烟测见 [第 61 阶段多文 RAG 验收](docs/multidoc-grounding-acceptance-2026-09-23.md)。

五篇原始论文的 BGE-M3 检索、BGE Reranker 重排与 DeepSeek Flash 跨论文生成现有严格端到端门禁：两轮直接评测及一次一键脚本复跑均为 3/3 用例、8/8 必需原文事实通过，并验证无依据数值的拒答。复现命令为 `.\scripts\run_real_pdf_comparison_e2e.ps1 -Gpu -Build`；数据来源、逐页金标、降级检测和边界见 [第 63 阶段真实 PDF 跨论文验收](docs/real-pdf-bge-deepseek-comparison-acceptance-2026-09-26.md)。

第 64 阶段已将同一门禁扩大到七篇论文、五组问答，并用 Edge 浏览器验证重复上传、页面答案、引用按钮到 PDF 原页高亮与拒答。复现命令为 `.\scripts\run_real_pdf_browser_e2e.ps1 -Gpu -Build`；14 条原文事实和浏览器验收边界见 [第 64 阶段真实 PDF 浏览器闭环](docs/real-pdf-browser-expanded-acceptance-2026-09-27.md)。

第 65 阶段建立了核心赛题交付门禁：v7→v1 真实版本去重、15 页扫描替代样本 OCR、真实 541 页教材断点续跑，以及七篇论文的 BGE + DeepSeek 连续三轮 15/15 后端用例验证。完整浏览器五组独立调用仍会偶发漏写已检索到的事实；官方原始扫描件也尚未取得，不能把该阶段成绩等同比赛最终交付。复现命令、失败机器报告与剩余边界见 [核心赛题交付门禁](docs/release-core-gate-acceptance-2026-09-27.md)。

第 66 阶段针对已检索到却被模型漏写的参数量和训练序列长度，增加按论文来源核对的数值事实完整性复核；只有原文锚点含精确数值时才做一次定向补充，补充结果仍通过现有引用与数值白名单。修复后后端三轮 15/15、两次完整浏览器各 5/5 通过；这些真实调用首轮恰好均已完整，因此“补救分支”由可控单元测试验证，尚不能宣称其真实触发率或通用问答完整率。详见 [数值事实完整性验收](docs/numeric-fact-completeness-acceptance-2026-09-27.md)。

首页的 Agent-first 信息架构、五类任务入口、原有深链兼容和响应式布局见 [Agent-first 前端界面验收](docs/agent-first-interface-acceptance-2026-09-18.md)。

2026-09-21 进一步将首页收敛为论文阅读与研究工作台，移除营销式 AI 文案、英文装饰标签和深色功能堆叠，并完成桌面/窄屏复核；详见 [研究工作台界面优化验收](docs/research-ui-polish-2026-09-21.md)。

Docker 默认前端已切换为 standalone 生产运行时，资源占用、静态资源加载和真实按钮点击结果见 [生产前端运行时验收](docs/production-frontend-runtime-acceptance-2026-09-18.md)。

Backend、Worker 与 Beat 的镜像内代码运行、健康检查、开发 Override 和一键诊断结果见 [生产 Backend 运行时验收](docs/production-backend-runtime-acceptance-2026-09-20.md)。

轻量/标准双运行模式、一键切换、Provider 门禁及当前机器资源实测见 [双运行模式验收](docs/dual-runtime-modes-acceptance-2026-09-20.md)。

生产 Compose 端口隔离、Caddy HTTPS、评审账号门禁、密钥预检和 Linux 部署入口见 [公网部署基线验收](docs/production-deployment-acceptance-2026-09-20.md)。

第 67 阶段已把第 66 阶段快进合入 `main`，并新增公网地址验收脚本与完整比赛交付清单。部署后可从外部网络运行 `./scripts/verify_public_demo.sh https://你的域名 standard`，检查 HTTPS、评审门禁、前后端、DeepSeek 与 BGE 配置；真实服务器尚未提供，因此当前只完成交付门禁，不宣称已经上线。详见 [公网演示交付门禁](docs/public-demo-release-gate-acceptance-2026-09-28.md) 和 [比赛交付清单](docs/competition-delivery-checklist.md)。

第 68 阶段将首页与五类研究工作区统一为克制的编辑式界面：使用暖灰纸张底色和单一学术蓝，压缩宣传式首屏，减少深色面板、阴影、圆角卡片与胶囊标签，同时保留 PDF 阅读器、引用图谱和代码预览所需的功能性深色画布。桌面、移动端及四个核心工作区已完成浏览器复核，详见 [编辑式前端界面验收](docs/editorial-ui-acceptance-2026-09-28.md)。

第 69 阶段进一步把首屏收敛为紧凑的应用壳：移除大幅落地页结构、侧栏编号和装饰性统计，统一工具标题与状态字体，并将浏览器原始网络错误转换为中文服务提示。桌面与移动端均无横向溢出，任务导航点击通过，详见 [应用壳界面验收](docs/application-shell-ui-acceptance-2026-09-29.md)。

第 70 阶段已形成 [比赛技术文档初稿](docs/competition-technical-report-draft.md) 和 [约 6 分 55 秒的演示视频脚本](docs/demo-video-script-draft.md)。技术初稿按 24–26 页规划六模块实现、AI 选型、测试证据、创新点与边界；视频脚本给出逐段画面、普通话解说、录制准备和失败备用方案。现有公网 Compose、Caddy 与验收脚本保持不变，服务器和域名将在临近提交时购置并完成最终上线验收。

第 71 阶段为技术文档增加了可复现的 PDF 排版流水线。安装 `requirements-docs.txt` 后运行 `python scripts/build_technical_report.py`，即可从 Markdown 初稿生成带封面、目录、页眉页脚、矢量架构图和截图规划的 A4 PDF；当前无正式截图版本为 17 页，完整渲染验收见 [技术文档排版草稿验收](docs/technical-report-layout-acceptance-2026-09-30.md)。

第 72 阶段将跨论文评测扩大为五组正向比较、两组拒答问题，并增加同一声明的双来源引用门禁以及多轮事实遗漏／安全拒答统计。19 项单元测试已通过；新版七案例尚未执行真实三轮模型评测。实现、复现方式和边界见 [跨文献稳定性评测门禁](docs/comparison-stability-gate-acceptance-2026-10-08.md)。

第 73 阶段修复了扫描作者网格中的机构丢失、单个带星号作者漏检和邮箱误入机构的问题。15 页扫描替代样本已恢复三家机构的精确列表，六篇／144 页原生论文回归和全部 222 项后端测试通过；扫描姓名仍存在一个字符误识别，不能宣称全名全部准确。报告与复现方式见 [扫描元数据验收](docs/scanned-metadata-acceptance-2026-10-08.md)。

## 下一里程碑

第 74–77 阶段已补充 [引用语境筛选](docs/citation-context-acceptance-2026-10-08.md)、[Future Work 人工核验](docs/future-work-review-acceptance-2026-10-08.md)、[本地录制检查](docs/recording-readiness-acceptance-2026-10-08.md) 和技术内容核对版。分支按阶段累积，`main` 仍为第 67–70 阶段。

2026-10-09，第 78 阶段已实际执行七案例三轮 BGE + DeepSeek：旧 v3 门禁 17/21，未达到发布要求。定位到 GPU 缺失信息被错误拼成已回答、以及 GPT-1 `trains` 词形导致的评测误报；旧结果完整保留，后续只针对失败项修复。见 [真实模型基线验收](docs/real-model-baseline-acceptance-2026-10-09.md)。第 77 阶段 PDF 的待验收说明是当时快照，待新成绩核对后更新。

第 79 阶段修复后，262 项后端离线测试通过，v4 真实三轮为 20/21、安全拒答 6/6；LayerNorm 偶发只回答一篇，发布门禁仍未通过。见 [GPU 拒答与词形修复验收](docs/grounded-gpu-refusal-acceptance-2026-10-09.md)。

第 80 阶段加入来源覆盖复核，v5 实际三轮为 20/21，其中一项是“子模块／子块”等义词误报。v6 对同一批原回答离线重新计分为 21/21、事实 51/51、拒答 6/6；不是新增三轮模型调用。日志出现一次向量召回降级，故仍不能声称每次都完整使用 BGE-M3。278 项后端测试通过，详见 [来源完整性与评测核对](docs/comparison-coverage-acceptance-2026-10-09.md)。

第 81 阶段为证据保留 `recall_mode`，标准门禁同时检查混合召回、重排和中间查询降级。真实 Edge 浏览器一轮 7/7、17/17 事实通过；LayerNorm 两来源另行完成真实页图像素与高亮定向复查。284 项后端、26 项前端测试通过。范围与限制见 [召回来源及浏览器闭环](docs/retrieval-provenance-acceptance-2026-10-09.md)。

第 82 阶段同步 [技术内容核对版](docs/competition-technical-report.md)、[带真实截图的技术 PDF](output/pdf/PaperPilot-technical-report.pdf)、[录制脚本](docs/demo-video-script.md) 和 [本地录制操作卡](docs/demo-recording-quickstart.md)。最终 PDF 为 14 页，已全页渲染检查，哈希与范围见 [材料同步验收](docs/submission-materials-acceptance-2026-10-09.md)。旧初稿保留为历史材料，完整 MP4 尚未录制。本机端口为 `http://localhost:3300/`（原 3200 被 Windows 保留）；其他机器以 `.env` 配置为准。公网配置不变，未宣称已上线。`main` 仍为第 67-70 阶段，最新版位于累积阶段分支。

第 83 阶段补齐单篇问答／综述的正文发布校验、抽取式降级标记和阅读器翻译保留门禁；296 项后端、26 项前端测试及类型检查通过，尚不等于新增真实模型验收。见 [生成与翻译门禁验收](docs/generation-safeguards-acceptance-2026-10-10.md)。

第 84 阶段为综述与写作新增明确文献选择，空范围不允许生成，避免默认外发全库；302 项后端、29 项前端测试及真实浏览器零生成调用检查通过。范围与复现见 [生成文献范围验收](docs/generation-scope-acceptance-2026-10-10.md)。

第 85 阶段在授权的公开语料及合成文本范围内完成真实综述、修复后的双论文写作框架、摘要翻译和 Markdown 下载验收；首次写作失败报告保留，三个类型分别通过，不宣称多轮稳定性。304 项后端测试通过，详见 [真实生成小样本验收](docs/real-generation-acceptance-2026-10-10.md)。

第 86 阶段确认公开首页翻译及双向滚动可用，划词格式失败已修复但真实复验待进行；317 项后端测试通过。详见 [阅读器双语验收](docs/bilingual-reader-acceptance-2026-10-10.md)。

第 87 阶段正式接收官方数据：39 个 PDF／1986 页可打开；原生解析、正文版本去重与 541 页恢复通过，官方扫描 OCR 因作者重音字符误识别未通过严格校验，扫描表格也待完善。四组为 3/4，不宣称官方全部通过。输入哈希、复现命令与后续范围见 [官方 PDF 首轮验证](docs/official-pdf-acceptance-2026-10-10.md)。

第 88 阶段用官方原题完成 9 次 BGE＋DeepSeek 问答及一次真实划词翻译，严格遵守 10 次授权、不自动重试。原机器 5/9，纠正“数值未明确归属 GPT-1”的误计后，同批答案离线来源复核为 4/9；原始失败记录完整保留。阅读器首页缓存、短选区和双向滚动三项通过；后端 326 项、前端 29 项离线回归通过。边界、逐题原因和下一步修复顺序见 [官方原题问答首轮验收](docs/official-rag-first-round-2026-10-10.md)。本轮不能替代旧七案例的历史成绩，也不能据此宣称比赛全部通过。

第 89 阶段补充带真实首页块的完整有序作者证据，旧块 ID 不变；官方 v1 第 6 作者的词法检索实际通过，零模型调用，330 项后端测试通过。新 BGE＋DeepSeek 生成仍待验收。见 [作者证据修复](docs/author-evidence-fix-2026-10-10.md)。

第 90 阶段修复 `175B`／`1750 亿` 等价数量被过滤的问题，并增加同一来源操作数支持的精确减法证明。首轮原始生成离线重放恢复了 GPT-3 最大参数量声明，未改写原始 4/9 成绩；343 项后端测试通过，零新模型调用。见 [数值证明修复](docs/numeric-proof-fix-2026-10-10.md)。

第 91 阶段为正式问答及会话增加逐模型完整性检查、双来源关系提示和部分回答标记；原始真实 BLEU 表格的离线工具重放已补全 26.36 与推导差值 2.04，不新增模型调用。355 项后端、29 项前端测试通过。真实模型联合结论仍待新授权复验，见 [答案完整性修复](docs/answer-completeness-fix-2026-10-10.md)。

第 92 阶段修复扫描无边框表格读取空原生文本层的问题，官方 15 页扫描件恢复 4 个表格候选，BLEU 表指定的 28.4／26.36 行值正确；复杂单元格及姓名 OCR 仍未严格通过，不以候选数量当作准确率。357 项后端测试通过，零模型调用。见 [扫描表格恢复](docs/scanned-table-recovery-2026-10-10.md)。

第 93 阶段接入首页作者原图区的补充 OCR，官方扫描件的 8 位精确姓名在本机和真实容器均通过；原生 v1/v7 回归 2/2，后端 365 项、前端 29 项通过。本地运行版本已更新；复杂表格仍待完善，官方原题新生成尚未复测。本轮零新增 DeepSeek 调用。见 [作者局部 OCR](docs/ocr-author-refinement-2026-10-10.md) 与 [第 89–93 阶段修复汇总](docs/official-failure-repair-2026-10-10.md)。

第 94 阶段在新授权范围内对五道失败原题各执行一次 BGE＋DeepSeek，新机器检查为 3/5、原文复核后端到端接受 2/5，实际调用 5 次且不自动重试。作者与 BLEU 已通过；BERT 两条双来源关系被过严完整性规则误判，参数题的附加声明出现排序／来源错误，GPT-3 上下文关键段落未召回。1085 个索引 Point、74 条混合召回／重排证据和 373 项后端离线回归已核对。历史第 88 阶段 4/9 不变，不拼接成新的九题成绩。详见 [五题失败项真实复测](docs/official-failed-retest-2026-10-10.md)。

技术 PDF 可复现构建（安装 `requirements-docs.txt`；下面是第 82 阶段快照）：

```powershell
python scripts/build_technical_report.py --source docs/competition-technical-report.md --output output/pdf/PaperPilot-technical-report.pdf --release --revision 8b888cf
```

1. 官方扫描件的严格姓名专项已修复；继续完善复杂表格单元格、小数点、公式及合并／旋转／跨页处理，不把候选数量当作准确率。真实 541 页教材已有分批解析与恢复门禁成绩；
2. 五道失败原题已完成一次授权复测，作者与 BLEU 通过；先修复 BERT 双来源关系误报、参数量附加声明的排序／论文归属错误，以及 GPT-3 上下文正文召回，再申请有限新生成，不用离线重放或混合历史成绩替代新原题结果；
3. 人工审校引用作用、跨论文结论和 Future Work 后续证据；持久化流程已实现；
4. 扩展可编辑图表列选择、统计检验与完整数据导出；
5. 继续评估保持原位排版的双语 PDF 输出；
6. 录制已核验的本地部分；临近提交购置服务器和域名，完成公网验收、补录上线镜头、更新文档真实信息和最终冻结。

更完整的边界说明见 [docs/architecture.md](docs/architecture.md)。
