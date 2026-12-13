# PaperPilot 科研助手

PaperPilot 将 PDF 阅读、证据问答、中英对照、论文发现、引用图谱及研究写作集中在一个工作区。标准模式使用 BGE-M3 召回、BGE Reranker 重排与 DeepSeek Flash 生成，前端为 Next.js／React，后端为 FastAPI／Celery，数据保存在 PostgreSQL、文件卷与 Qdrant。

本源码包对应固定 Git 提交，完整提交号见本文末尾。完整开发历史见 https://github.com/Sana-114/PDF-AGENT 。打包仅替换此 README 为提交版说明，其他所选文件读取自该提交，不混入本地未提交修改。

## 安装运行

准备 Docker Compose 和 PowerShell。标准模式首次启动需要下载镜像与模型。GPU 模式还需兼容的 NVIDIA 容器环境。在项目根目录复制环境模板。

```powershell
Copy-Item .env.example .env
Copy-Item .env.bge.example .env.bge
```

在本地 .env 中填写自己的 LLM_API_KEY，并设置 LLM_PROVIDER=deepseek、LLM_MODEL=deepseek-flash、LLM_BASE_URL=https://api.deepseek.com。标准模式使用本地 BGE-M3 和 BGE Reranker，首次运行需要下载模型，CPU 模式可直接用模板。模板默认 mock 仅供开发，不是真实模型验收模式。

```powershell
pwsh -File scripts/start.ps1 -Mode standard
pwsh -File scripts/status.ps1
```

默认前端 http://localhost:3000，后端 http://localhost:8000，具体以环境模板及状态输出为准。上传公开 PDF 后等待解析，选定文献进行问答，点击证据核对原页。阅读器可打开中英对照，分别从原文、译文定位对应内容。

## 试用选题分析

上传 LoRA 与 QLoRA 两篇论文，在“跨论文对比”中打开“选题分析”。输入“LoRA 投影”，查找并选用两篇论文，查看两个实验的比较基线。点证据可打开原页。在“整理研究计划”中补充分组、控制变量、指标和否证条件，下载 Markdown。切换选题前请先下载。

核查研究假设为可选操作。可先查看将发送的原句，再决定是否使用模型。调用外部模型会发送所选片段和问题，可能产生费用。离线整理计划无需发送给模型。

## 测试与复现

在 backend 目录使用独立 Python 环境执行以下命令。宿主机运行 OCR 测试需要安装 Tesseract 的 eng、chi_sim、pol 语言包，并设置 TESSDATA_PREFIX。

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

在 frontend 目录使用 Node.js 22 或 24 执行以下命令。

```powershell
npm ci
npm test
npm run typecheck
npm run build
```

## 专项验证

- 本地指标核对可在 backend 下运行 `python -m scripts.evaluate_metric_review ../pdf ../results/metrics.json --full-text`。把示例路径 ../pdf 换成官方测试目录。加入 --bge 前，需配置当前进程可访问的向量服务、重排服务和 Qdrant。可用 `python scripts/check_bge_services.py` 检查本地模型服务。
- 如需在独立测试库复现跨论文问答，先按 docs/pdf-regression-corpus.json 中的来源与哈希准备 backend/evals/real_pdf_comparison_grounded.json 指定的论文，上传并完成索引。配置后端进程使用同一测试库、BGE 及 DeepSeek。在 backend 下执行 `python -m scripts.evaluate_real_pdf_comparison --output ../comparison.json --strict`。此步骤会调用外部模型。
- 上一步通过后，可在安装了浏览器的环境中进入 frontend，执行 `npm run test:e2e:real-pdf -- --url http://localhost:3000 --backend-report ../comparison.json --output ../browser.json`。更改端口时请同步修改 URL。
- 若要运行导出的 Matplotlib 绘图脚本，可另装 backend/requirements-plotting.txt。公网配置见 [部署说明](docs/public-deployment.md)。

## 版本与范围

完整作品中的 PDF 介绍了系统架构及历次测试的样本范围。精简包提供可独立运行的应用测试，历史批次工具与完整测试保留在 Git 仓库中。模型、密钥、第三方论文、运行数据库与本地依赖均需自行准备。正式公网地址及体验账号尚待部署。
