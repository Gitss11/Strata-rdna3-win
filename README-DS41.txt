Strata DeepSeek-V4.1-Flash Coder 最终结果（2026-11-23）

模型：ISTA-DASLab/DeepSeek-V4.1-Flash-1017-GSQ-RCO-Coder
- 5 个模型分片 + Engram 第 6 分片，72.12GB transformer，每层保留 192/384 专家。
- 无 DSpark 草稿器；mmproj 为 deepseek41v，但当前服务不开图片。
- 引擎：本机编译 engine-dsv41\strata-dsv41.exe，0.1.49.1，gfx1100 HIP。
- 专家包：O:\Strata-data\packs\deepseek-v4.1-flash-coder
- 烟雾测试：通过（“The capital of France is Paris.”）。

实测结果（36/38 token 提示，128 token 输出，3 次预热 + 4 次测量，取中位数）：

  GPU 模式：32.8 tok/s（31.3–33.8）
    13.44GB 专家在 24GB 显存，53.1GB 在 CPU 通道，48GB RAM 专家缓存；
    2GiB 显存预留，约 2.1GB 总余量；14 线程。
  CPU 模式：13.55 tok/s（13.4–13.7）
    66.2GB 专家全部在内存/CPU，48GB RAM 缓存；约 14.5GB 显存空闲；14 线程。

最终配置：
- GPU：--vram-experts 1.0 --reserve-mib 2048 --ssd-cache 48 --max-context 8192 --dspark none
- CPU：--vram-experts 0   --reserve-mib 2048 --ssd-cache 48 --max-context 8192 --dspark none

关于官方调优器的 199%：
- 第一次运行是冷读 72GB 分片，后续运行页面缓存变热；
- 这个 Coder 包没有 DSpark 草稿器，引擎日志也没有加载草稿器；
- 标准配置 29.7 tok/s，DSpark 配置 30.8 tok/s（噪声内），
  真正的提升来自 48GB RAM 缓存 + 2GiB 显存预留（32.8 tok/s）。
- 官方 tools\dsv41\tune.py 会误把冷缓存当 DSpark 收益，不建议再跑；
  TUNE-DS41.bat 现在只显示说明，不改配置。

启动：
- 桌面快捷方式：Strata DeepSeek GPU / Strata DeepSeek CPU。
- 或 START-DS41-GPU.bat / START-DS41-CPU.bat。
- 端口 47841；两个模式共用，先启动一个。
- 不要与 Qwen 服务同时运行：GPU 模式约需 60GB 内存 + 20GB 显存；
  CPU 模式约需 75GB 内存 + 6GB 显存。
- GPU 模式速度优先；CPU 模式释放约 14.5GB 显存，速度约慢 2.4 倍。

检查/重建：
- 只检查：PREPARE-DS41.bat --check-only
- 专家包或模型文件变动后：PREPARE-DS41.bat --rebuild
- 复测：.venv\Scripts\python.exe -X utf8 rdna3\ds41_server_test.py

注意：
- context 8192 是引擎已验证的尺寸；本次未测更长上下文。
- 测速是 38 token 提示 + 128 token 输出，不是长提示或长时间稳定性测试。
- CPU 模式 2.00/2.25 通用版会超出 128GB；本 Coder 版约 75GB，能放下。
- 现有 Qwen 配置/引擎未改；engine-dsv41 已加入 .gitignore，未提交 Git。
