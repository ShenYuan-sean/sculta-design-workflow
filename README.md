# Sculta 结构设计工作流

把尺寸、装配关系、生成脚本和验证依据留在源码里。换一台电脑或开启新的 Codex 会话，仍能从同一个版本重新生成模型，核对改动的影响。

<img src="docs/bracket.png" width="320" alt="Sculta 导出的五孔安装板，中心为大通孔，四角各有一个安装孔">

| 入口 | 用途 |
| --- | --- |
| [五孔安装板](examples/demo/) | 用一个小零件练习读参数、改孔距、导出和回读 |
| [Codex 工作约定](AGENTS.md) | 交代源码入口、设计变更顺序和交付边界 |
| [设计记录模板](docs/record.md) | 记录设计理由、参数前后值、检查结果和未决事项 |
| [项目目录](projects.json) | 获取有权限的独立设计仓库，公开示例无需这些权限 |

## 首次运行

准备 Git、Python 3.11 或更新版本、Node.js 22 或 24。建议用 Git 递归克隆，使固定版本的 Sculta 和工作流一起到位。示例直接调用仓库里的 WASM，无需安装 Rust 或 Python 第三方包。

```sh
git clone --recurse-submodules https://github.com/ShenYuan-sean/sculta-design-workflow.git
cd sculta-design-workflow
python workflow.py check demo
python workflow.py build demo
```

已经克隆但缺少 Sculta 时，运行 `git submodule update --init sculta`。GitHub 的源码 ZIP 没有子模块内容或 Git 元数据。工作流使用 Git 选择构建文件，建议从克隆目录运行。

安装板的设计基线为 68 × 42 × 5 mm，四个安装孔横向中心距 50 mm。运行成功后，在终端显示的 `.work/demo-…/demo/` 目录查看 `parts/bracket.step` 和 `build/preview.png`。上一级有输入散列、分步日志和结果清单。打开 `01-verify.log` 可以看到最小净距 5.75 mm。

**试着让 Codex 接手**

> 先读 AGENTS.md 和 examples/demo/README.md。把安装孔横向中心距从 50 mm 调到 54 mm，保持外形、厚度、纵向孔距和孔径不变。重建并说明最小净距变到多少，记录设计理由。

预期最小净距为 4.75 mm。孔距改到 60 mm 时净距只有 1.75 mm，示例的 3 mm 校验会失败。这个判据只为演示而设。

## 建立自己的结构项目

```sh
python workflow.py new fixture
python workflow.py build fixture
git -C fixture status
```

命令会复制可运行的安装板示例和设计记录模板，在 `fixture/` 初始化独立的本地 Git 仓库。已有目录不会被覆盖。替换建模源码、README、AGENTS 和校验脚本，再调整该项目自己的 `design.json`。按小步提交参数、验证代码及设计记录，后续可以用 `git -C fixture log -p -- bracket.sculta` 追溯变更。

已有的独立 Git 项目也可以放在工作流根目录，按 [示例清单](examples/demo/design.json) 添加 `design.json`。本地项目可以直接用目录名运行，名称支持中英文、数字、连字符和下划线。需要共享克隆入口时在 `projects.json` 加一个别名，字段为 `path`、`repo` 和可选的 GitHub `owner`。公开目录只登记可披露的项目信息。

| 清单字段 | 含义 |
| --- | --- |
| `version` | 本次构建使用的目录，相对项目根目录。单版本可用 `.` |
| `inputs` | 原件路径到 SHA-256 的映射，路径相对项目根目录，散列对应解压后的原件 |
| `compressed` | 可选。列出使用 XZ 保存的原件路径，仓库跟踪同名文件加 `.xz` |
| `source`、`export` | Sculta 入口与输出文件，相对版本目录 |
| `scene` | 默认 true，导出全部命名对象。单件使用 false 可保留原始单实体命名 |
| `steps` | 依次执行的参数数组。首项选择 python、node、uv 或 cad，后面填脚本路径和参数 |
| `outputs` | 构建后应存在的非空文件，相对版本目录。脚本仍需独立验证几何和功能约束 |

`python` 使用当前解释器，`uv` 运行声明了依赖的 Python 脚本，`cad` 通过 uv 使用 Python 3.13、cadquery-ocp-novtk 8.0.1.1.0 和 NumPy 2.4.4。项目脚本会在本机执行，先审阅来源和依赖。构建副本只隔离文件输出，不提供安全沙箱。

## 接续已有设计

以下四个项目各自管理源码、原始输入、版本演进和评审包。需要对应私有仓库的读取权限。当前自动化入口覆盖各项目最新的设计基线，旧版本可对照源码和说明。

| 项目 | 别名 | 获取项目 |
| --- | --- | --- |
| 测功机 | `d2` | `python workflow.py clone d2` |
| 机械臂 | `arm` | `python workflow.py clone arm` |
| 水下防水关节电机 | `uw57` | `python workflow.py clone uw57` |
| ROV | `rov` | `python workflow.py clone rov` |

默认通过 GitHub SSH 克隆。使用 HTTPS 凭据可在命令末尾追加 `--https`。有全部权限时可以运行 `python workflow.py clone all`，已有目录会跳过。更新单个项目时先检查工作区，再在对应目录执行 `git pull --ff-only`。需要精确复现时按项目的 Release 标签或提交检出。

```sh
python workflow.py check arm
python workflow.py build arm
```

- `check` 校验原始文件并对 Sculta 入口做严格求值。它不运行 Python 总装检查。
- `build` 复制当前 Git 工作区里的源码、输入和未忽略的新文件，在独立目录执行生成、回读和检查。包括尚未提交的修改。上次的缓存、二进制输出和被忽略的本地文件不会作为输入。每次运行使用新的目录，失败时保留日志。
- `restore` 可把压缩原件恢复到项目目录，遇到内容不同的已有文件会停止。常规构建会在副本中自动解压。
- 这四个设计的完整构建建议使用 Windows、Node.js 24、npm 和 uv。首次运行可能联网获取 Python 与查看器依赖，部分脚本使用 Windows 字体。工作流先检查 CAD 依赖缓存，缺失时尝试下载。随后各个 `cad` 步骤都在 uv 离线模式下执行。单独声明依赖的 `uv` 脚本和 npm 查看器仍可能需要网络。
- 默认重建只包含项目清单中的步骤。渲染、专项试算、图纸和评审包按项目说明另行生成。源码里的部分说明链接指向本地重建结果，直接阅读对应 Release 可查看已归档的文件。
- 构建完成后检查 `inputs.json` 中的基线提交、源码散列、原件和上游版本，查阅逐步日志与 `result.json`。大型装配会花较长时间和磁盘空间。自行保留所需记录后可清理不再使用的构建副本。

## 更新 Sculta

[Sculta 上游](https://github.com/wrong-nebula/sculta) 作为子模块单独跟踪，工作流提交固定一个上游版本。现有基线为 [ad920b8](https://github.com/wrong-nebula/sculta/tree/ad920b892b0e4db71b7876c4367418a1d02ffeca)。只想同步已验证的工作流时执行以下命令。

```sh
git pull --ff-only
git submodule update --init sculta
```

要试用上游最新 main，先确认 `git -C sculta status --short` 无本地改动、工作流没有已暂存的 submodule 变更。获取后先看改动，再试用候选版本。

```sh
git -C sculta fetch origin main
git -C sculta log --oneline HEAD..origin/main
git submodule update --remote --checkout sculta
python workflow.py build demo
```

对受影响的项目重跑 `check` 和 `build`，比较零件数量、接口、孔系和干涉。通过后运行 `git add sculta` 和 `git commit -m "更新已验证的 Sculta 版本"` 记录新指针。若未暂存新指针，运行 `git submodule update --checkout sculta` 即可回到锁定版本。工作流没有自动覆盖上游的定时任务。

## 保存设计过程和大文件

STEP 可以传递精确几何。参数依赖、约束来源和备选方案应写入建模脚本、断言和设计记录。每次提交保留能解释一次决定的最小变更。后来的 Codex 会话可据此重建，不依赖原始聊天。

- 在项目自己的 Git 仓库跟踪原件、参数脚本、建模与检查代码、BOM、工程说明和少量评审图。对原始 STEP/STP 使用 `binary` 属性保护换行和散列。更换原件后要重新核对坐标系和实体编号。
- 建议将可再生的总装 STEP、GLB、嵌入网格的离线 HTML 和 ZIP 放到对应版本的私有 Release，附 SHA-256。需要跟踪超大原件时可以无损压缩，或使用 Git LFS。[GitHub 大文件说明](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)
- 公开仓库默认忽略根目录中新放入的工程。不要强制添加私有设计目录。发布评审包前检查模型分发权限、机器路径和敏感信息。上游源代码和许可见 [sculta](https://github.com/wrong-nebula/sculta)。
