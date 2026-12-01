# Questions for the handoff's author (2026-11-30)

Context: [our review](../../../docs/handoff-review-2026-11-30.md) of the
[HQ blind-recovery handoff](../../../docs/received-hq-blind-recovery-handoff-2026-11-30.zh.md). A Chinese version
follows the English one.

## What we reproduced

- **Your numbers reproduce exactly** with our own read-only probe of the ETSI TS 26.443 reference decoder
  (`probe/`): the four continuity cosines and the envelope MAD range for group 43752489.
- **Same-role continuity agrees with your key.** Continuity across cycles within one role is a statistic you did
  not use. It ranks your value first of 256 for 24 of the 27 hidden bytes. Wrong keys optimised on your
  statistic manage that for only 6 of 76.
- **A decoder-side termination check agrees.** It tests that the TCQ arithmetic block ends and pads exactly as
  the encoder leaves it, and passes 11,158/11,158 genuine frames. Your key passes it on all 37 LR frames.
- **Every two-byte enumeration agrees.** We enumerated all 65,536 values of (p24, p27) for roles 1–3 and of
  (p27, p30) for roles 1–2, with the other bytes at your key. No survivor of the termination check beats your
  key on either continuity statistic.
- **Your j10 classes reproduce.** The termination check alone narrows role 1 j10 to e0–e3 and role 2 j10 to
  42/43, exactly your classes.

## What we could not check, and our questions

1. **Tools and pools.** Can you share the six probe tools and the exact commands? Can you also share the
   intermediate pools for 43752489: the 1,784 and 5,668 prefix lists, the Stage-4 survivor lists, and which
   gate eliminated each survivor?
2. **Gate false-pass rates.** For each Stage-5 gate, how often does it pass a wrong key that still decodes, for
   example the Stage-4 survivors you finally rejected? How many complete keys entered Stage 5?
3. **Blind validation.** Has any stage been run blind on bytes with known truth? Examples: role 0 hidden, role 1
   j0–j4 hidden, or synthetic encodes with planted masks. What exact-recovery and false-accept rates did it
   reach?
4. **Other groups.** How many other groups did you attempt, and how did each end: accepted, abstained or failed?
   Did the method ever produce a key for a group where the key could be checked?
5. **Gate definitions.**
   - What exactly does probe-layout re-encode and compare: which bit ranges, and is the envelope mode choice
     re-derived?
   - What spectrum does hq-spectral-replay take as input?
6. **Invariant bins.** Is `hq_pulse_probe`'s `inp_vector` taken after `RestoreTCQdec`?
   - The LSB-TCQ path is decoded from the end of the TCQ block and adjusts up to 20 magnitudes in any band. We
     see early bins change with the suffix in 37% of frames.
   - How do you reconcile that with "100% determined before p21"?
7. **Envelope horizon.** How does Stage 1 handle frames whose envelope ends after bit 104? That is 16–19% of
   0xF8 frames in our archives.
8. **σ and score definitions.**
   - For the σ figures: how many baseline draws, and which bytes were randomised?
   - The exact definition of `mdct_z_sum`, and of `ref_norm` in `hit`.
9. **check_ber.** In the 180-frame check, were roles 1–3 of the neighbouring groups erased?
10. **False-positive arithmetic.** 25% per frame over 8–9 frames, from more than 9 × 10^11 masks, gives about
    10^6–10^7 survivors, not tens to hundreds. Is there a step we are missing?
11. **Fixed point.** Which TS 26.442 version and build did gate 5 use? Does the float-vs-fixed correlation differ
    at all between your key and wrong keys that still decode?

---

# 致交接文档作者的问题（2026-11-30）

## 我们已复现的部分

- **数值精确复现。** 我们基于 ETSI TS 26.443 参考解码器自建只读探针（`probe/`），对超帧 43752489 精确复现了四个
  连续性余弦值和包络 MAD 区间。
- **同角色连续性与你的密钥一致。** 同一 Role 跨周期的连续性是你没有使用过的统计量。它在 27 个未知字节中有 24 个
  把你的取值排在 256 个候选里的第 1 名；以你的统计量为目标优化出来的错误密钥，76 个字节里只有 6 个能做到。
- **解码端终止检查与你的密钥一致。** 该检查判断 TCQ 算术块的结束与零填充是否与编码器输出完全一致，在
  11,158/11,158 个真实帧上通过。你的密钥在全部 37 个 LR 帧上通过。
- **所有双字节穷举都支持你的密钥。** 在其余字节取你的密钥值时，我们穷举了 Role 1–3 的 (p24, p27) 和 Role 1–2 的
  (p27, p30) 全部 65,536 种取值。通过终止检查的候选中，没有任何一个在任一连续性统计量上超过你的密钥。
- **j10 等价类复现。** 仅凭终止检查，Role 1 j10 即收窄为 e0–e3，Role 2 j10 收窄为 42/43，与你给出的等价类完全一致。

## 我们无法核验的部分与问题

1. **工具与候选池。** 能否提供六个探针工具及具体命令？以及 43752489 的中间候选池：1,784 与 5,668 条前缀列表、
   Stage 4 存活列表，以及每个存活候选被哪道门限淘汰？
2. **门限误通过率。** Stage 5 每道门限对“仍可解码的错误密钥”（例如最终被淘汰的 Stage 4 存活者）的误通过率是多少？
   共有多少个完整密钥进入了 Stage 5？
3. **盲测验证。** 是否有任何阶段在已知真值的字节上做过盲测？例如隐藏 Role 0、隐藏 Role 1 的 j0–j4，或在植入掩码的
   合成编码上测试。精确恢复率和误接受率分别是多少？
4. **其他超帧。** 你还尝试过多少个其他超帧？每个的结果如何：接受、放弃还是失败？该方法是否曾在可以核验密钥的超帧上
   产出过密钥？
5. **门限定义。**
   - probe-layout 具体重编码并比较哪些内容：哪些比特范围？是否重新推导包络模式选择？
   - hq-spectral-replay 的输入频谱是什么？
6. **不变频仓。** `hq_pulse_probe` 的 `inp_vector` 是否取自 `RestoreTCQdec` 之后？
   - LSB-TCQ 路径从 TCQ 块末尾解码，可在任意频带调整最多 20 个幅度值。我们观察到 37% 的帧中早期频仓会随后缀变化。
   - 这与“p21 之前 100% 确定”如何调和？
7. **包络边界。** Stage 1 如何处理包络在 bit 104 之后才结束的帧？在我们的存档中这类帧占 0xF8 帧的 16–19%。
8. **σ 与得分定义。**
   - σ 数值的基线抽样次数是多少？随机化了哪些字节？
   - `mdct_z_sum` 的确切定义，以及 `hit` 中 `ref_norm` 的定义。
9. **check_ber。** 在 180 帧检查中，相邻超帧的 Role 1–3 是否按擦除帧处理？
10. **假阳性估算。** 从超过 9 × 10^11 个掩码出发，每帧 25% 的通过率连乘 8–9 帧，约剩 10^6–10^7 个，而非数十至上百个。
    是否有我们遗漏的步骤？
11. **定点实现。** 门限 5 使用的是哪个版本、哪次构建的 TS 26.442？你的密钥与仍可解码的错误密钥之间，浮点与定点的
    相关系数是否有任何差别？
