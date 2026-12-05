# インストール方法

以下のいずれかの方法でインストールしてから、[必要な環境](#必要な環境)を 1 回確認してください。

## skills CLI

```bash
npx skills add t-0hmura/peer-review
```

更新:

```bash
npx skills update
```

## GitHub CLI

```bash
gh skill install t-0hmura/peer-review peer-review
```

更新:

```bash
gh skill update
```

## Claude Code プラグイン

```bash
claude plugin marketplace add t-0hmura/peer-review
claude plugin install peer-review@t-0hmura
```

更新:

```bash
claude plugin marketplace update t-0hmura
claude plugin update peer-review@t-0hmura
```

## Codex プラグイン

```bash
codex plugin marketplace add t-0hmura/peer-review
codex plugin add peer-review@t-0hmura
```

更新:

```bash
codex plugin marketplace upgrade t-0hmura
codex plugin add peer-review@t-0hmura
```

## Antigravity プラグイン

```bash
agy plugin install https://github.com/t-0hmura/peer-review
```

更新: 同じコマンドを再実行します。

## 手動でのクローン

```bash
git clone https://github.com/t-0hmura/peer-review ~/peer-review
mkdir -p ~/.claude/skills && ln -s ~/peer-review/skills/peer-review ~/.claude/skills/peer-review                  # Claude Code
mkdir -p ~/.agents/skills && ln -s ~/peer-review/skills/peer-review ~/.agents/skills/peer-review                  # Codex
mkdir -p ~/.gemini/config/skills && ln -s ~/peer-review/skills/peer-review ~/.gemini/config/skills/peer-review    # Antigravity
```

更新:

```bash
git -C ~/peer-review pull
```

<a id="requirements"></a>

## 必要な環境

Python 3.9 以上（標準ライブラリだけ）と、使うモデルのコマンドラインツール（Claude Code の `claude`、Codex の `codex`、Antigravity の `agy`）が必要です。ツールはインストールしてログインしておいてください。査読は 2 本以上終われば進むので、3 つのツールのうち 2 つあれば足ります。PDF を渡すときは、pdftotext（poppler）か Python の pypdf があれば、text だけを読む査読役（Gemini）にも本文が渡ります。インストールしたスキルのディレクトリ（`SKILL.md` がある場所）で以下を実行してください。

```bash
python scripts/peer_review.py --help
```

サブコマンドとモデルの名前が表示されます。
