# `peer-review` skill v1.0.0

[![License](https://img.shields.io/github/license/t-0hmura/peer-review)](LICENSE)

[English](README.md) | 日本語

**AIエージェント**に、複数のモデルの査読役と、決まった基準で判定するeditorによる**論文原稿の査読**を行わせるskillのプラグインです。判定を査読役から切り離すので、毎回revisionを求められて査読が終わらなくなることを防げます。本文とSupporting Information（Word・LaTeX・PDF・Markdownなど、形式は問いません）をもとに、必須項目を1件ずつ原稿と照合したうえで判定の通知を作成させ、改稿の回ではその項目で指摘した問題が解決したかだけを確認させることができます。

独立した査読をまとめる[The AI Scientist](https://arxiv.org/abs/2408.06292)のmeta-reviewと、妥当でない弱点の指摘を除く[DIAGPaper](https://arxiv.org/abs/2601.07611)を参考にしています。


## 使用例

> manuscript.md を、peer-review skill で Software: Practice and Experience の査読者として査読してください。

エージェントは判定を報告し、判定の通知 `decision.md` を書きます（以下は抜粋）。

```text
## Required

**R1 · I1 · Class (a) · Abstract, line 4, and Table 1.** The abstract’s 3.1× figure conflicts with the reported maximum of 2.4×. State that the largest observed speed-up was 2.4× for the random-swap family at 0.1% out of place.

**R2 · I2 · Class (b) · Abstract, line 4.** The claim that Run-Merge is the fastest general-purpose sort exceeds a comparison with one baseline. Replace it with a statement about the observed performance against the tested `std::sort` implementation on the specified workloads.

...

DECISION: Minor revision
REQUIRED: 17
```


## インストール方法

AIエージェントに、「https://github.com/t-0hmura/peer-review のskillをインストールして」と指示してください。使用している環境に合わせて、[このドキュメント](docs/install.ja.md)のいずれかの方法でインストールできます。


## 使い方

エージェントに、たとえば次のように指示します。

> このフォルダの本文と Supporting Information を、peer-review skill で [雑誌名] の査読者として査読してください。

これにより、エージェントはファイルを変換し、系統の異なる3体の査読役に独立に査読させ、指摘を1件ずつ原稿と照合して誤った指摘と、原稿が既に扱っている論点への指摘を除いたのち、判定を書きます。1回に約1時間かかります。出力は `decision.md`（判定の通知）と、`ledger.md`（まとめた論点とその扱い）、`checks/`、`reviews/` です。

改稿した後は、次のように指示します。

> 改稿した原稿と回答書を、peer-review skill で前回の判定に照らして確認してください。

これにより、エージェントは前回の必須項目、回答書、変更した箇所だけを読み、原稿全体を査読し直すことはしません。


## 試したモデル

acceptされた原稿1本の、第1回の査読を受けた版とaccept版で試しました。査読役を Sonnet 5.5 max、Astra 6.2 max、Gemini 4 Neon high、照合とまとめの担当を Sol 6.2、editorを Sonnet 5.5 max としたとき、どちらの版もMinor revisionとなり、第1回の版の必須項目には、雑誌の査読者が挙げた10項目のうち4項目と、1項目の一部が含まれていました。必須項目の件数は、同じ論点でもeditorに判定させるたびに9〜17件と変わりました。


## 限界

必須項目はモデルによる提案です。対応する前に、1件ずつ原稿と照らして確認してください。

厳しい判定が出ることがあります。一般に、AIによる査読（特にClaudeとCodex）は人間による査読より厳しい場合が多いように感じます。判定を読むときの参考にしてください。


## ライセンス

`peer-review` skillは、Apache License 2.0 の下で配布されます。詳細は `LICENSE` を参照してください。


## ヘルプ

質問、不具合の報告、機能の要望は [Issues](https://github.com/t-0hmura/peer-review/issues) に投稿してください。
