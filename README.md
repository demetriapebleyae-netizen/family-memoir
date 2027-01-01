# Family Memoir · 家庭回忆录导演

[English](README.en.md) · [看 9 秒虚构样片](share/院灯_v1.mp4) · [访谈规则](family-memoir/references/interview.md) · [隐私说明](PRIVACY.md)

从一句“小时候，院灯一亮就该回家了”开始，跟着讲述人的回答追问，核对人物与年份，再把获准使用的素材剪成一部家人能逐章审阅的短片。

![虚构示例《院灯》的三个画面，清晨、黄昏、回家](share/preview.jpg)

**当家人更正一件事，哪些地方需要重看？** 示例中，F02 记录了在院里种花的爱好。查一次能定位 S02 的字幕和 S03 的旁白。若家人只说字幕通过，Skill 会保留上次认可的整片，单独记录这次意见。

## 选一种方式开始

### 直接聊，无需视频工具

在能读取本仓库的 AI 助手中输入以下内容。试用无需提供照片、录音或真实姓名。

> 请读取 family-memoir/SKILL.md，主持一场虚构访谈。我记得厂门口的铃声。请沿着回答自然追问，允许跳过，暂不保存。

如需在 Codex 中重复使用，将整个 `family-memoir` 文件夹复制到目标仓库的 `.agents/skills/` 下，确认文件路径为 `.agents/skills/family-memoir/SKILL.md`。也可以放在个人目录 `$HOME/.agents/skills/`。先检查同名旧版，避免覆盖。输入 `$family-memoir 开始虚构访谈`。未显示时重启 Codex 后再试。[官方说明](https://learn.chatgpt.com/docs/build-skills)

### 跑一次来源查询

以下命令在解压后的仓库根目录运行，使用 Python 3.10+ 标准库。若系统只有 python3，将 python 换成 python3。

~~~sh
python -B -X utf8 family-memoir/scripts/memoir_trace.py family-memoir/assets/example.json --find F02
~~~

期望命中 S02 和 S03。换成 P01 可以查人物出镜。没有标注的关系不会自动出现。

### 自己生成《院灯》

需安装 FFmpeg、ffprobe 和中文字体。先检查依赖，再指定一个不存在的输出目录。演示会绘制三幅场景，生成 9 秒静音字幕短片，不读取相册、不调用模型。

~~~sh
python -B -X utf8 family-memoir/scripts/demo.py --check
python -B -X utf8 family-memoir/scripts/demo.py ../memoir-demo
~~~

打开输出目录下的 **05_成片剪辑/院灯_v1.html**，点击“回家”应跳到第 6 秒。移动网页时请带上同名 MP4。若缺 reset_sar 或 subtitles，换用提供相应滤镜的 FFmpeg 构建。若字幕变成方块，检查中文字体。[制作说明和手写时间线示例](family-memoir/references/tools.md)

## 从访谈到交付

| 要做的事 | 使用方法 | 需要人判断的事 |
|---|---|---|
| 访谈、暂停和续访 | [访谈说明](family-memoir/references/interview.md) | 哪些话可以保存、哪些问题应该停下 |
| 追溯镜头 | [事实和人物编号](family-memoir/references/trace.md) | 参考图是否可信，是否漏标 |
| 审核字幕和旁白 | [逐句评审](family-memoir/references/fact-review.md) | AI 标出的冲突是否成立 |
| 分章看片与定稿 | [审片与修改](family-memoir/references/production.md) | 家人认可了哪一部分、哪一版 |
| 归档 | [只读盘点](family-memoir/references/archive.md) | 保留原件与必要依赖 |

## 边界与验证

AI 助手负责访谈和语义判断。Python 脚本不启动模型，不合成声音或生成角色视频。演示答卷是固定样本。脚本校验不能证明历史真实、人物相似或叙述准确。

**真实项目放在仓库外。** 来源清单包含完整时间线，不能随样片分享。使用联网助手前先确认资料授权。提交问题请仅用虚构数据。

~~~sh
python -B -X utf8 -m unittest discover -s . -p "test_*.py"
~~~

项目来自家庭回忆录制作实践，与 Codex 协作开发。[贡献指南](CONTRIBUTING.md) · [版本说明](CHANGELOG.md)

## 许可

项目采用 [MIT License](LICENSE)。分发软件或其实质性部分时请保留版权及许可声明。家庭素材不随项目提供，使用者仍需单独确认所用素材的权限。

## 续作与自动审片

用[项目记录](family-memoir/references/continuity.md)保留决定、人物与场景依据和复盘经验。复杂审片可在允许时按需分工。已安装 FFmpeg 和 ffprobe 时，从仓库根目录试跑虚构样片：

~~~sh
python -X utf8 family-memoir/scripts/review.py "share/院灯_v1.mp4"
~~~

样片刻意静音。输出的秒数供回看，家人决定是否修改。详见[审片说明](family-memoir/references/review.md)。
