# muse-voice-clean

用一段参考录音，给你的 Muse 换一个你喜欢的声音。

一个干净、最小的 Python 脚本（纯标准库，零依赖），调用 OpenBMB
VoxCPM2 在 Hugging Face Spaces 上的公开 demo，把 3–10 秒参考录音的
音色克隆出来，念任意文本。没有本地模型、不用显卡、不用 API key。

## 用法

准备一段 3–10 秒的干净人声录音（没音乐、没背景噪音），并记下
录音里一字不差的原话——克隆效果靠这个对齐。

```bash
python3 say.py --text "要说的话" --out out.wav \
  --ref 参考录音.wav --prompt-text "参考录音里的原话"
```

也可以把录音固定放在 `reference/ref.wav`、原话写进
`reference/prompt.txt`，之后只传 `--text` 和 `--out`。

长文本会自动按句分段生成再拼接（拼接需要 ffmpeg；单段不需要）。
失败自动重试一次。免费 demo 可能排队或暂时不可用，等几分钟再跑。

## 效果说明：推荐 Fish Audio

实测对比：本脚本的 VoxCPM2 免费 demo 能用，但语气和语速容易跑偏，
参考素材和原话稍有对不齐还会生成怪声。想要自然、像本人的效果，
推荐 [Fish Audio](https://fish.audio/)：即时克隆吃 10–30 秒干净
参考素材，音色和节奏稳得多，有免费额度可试，API 按量计费也不贵。
本脚本适合零成本尝鲜和额度用完时救急，长期用还是上 Fish。

## 说明

- 唯一的网络去向是 `openbmb-voxcpm-demo.hf.space`：
  参考录音和要念的文本会上传到这个公开 demo。
- 只克隆你有权使用的声音（你自己的，或经本人同意的）。
- 生成的语音请标注为 AI 合成。
