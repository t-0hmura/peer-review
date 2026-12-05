"""Clean Markdown copies of Word documents for blind reviewers.

Tracked changes are accepted (insertions kept, deletions dropped), comments are
dropped, figures are extracted in body order, tables become Markdown tables,
non-breaking hyphens and the common OMML structures (delimiters, sub/superscripts,
fractions) are kept as text.

usage: docx2md.py OUTDIR LABEL=path.docx [LABEL=path.docx ...]
Writes OUTDIR/LABEL.md and OUTDIR/figures/LABEL_imageNN.ext and prints one line
per document with the counts to check against the original.
"""
import hashlib
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as E

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
M = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
SKIP = {'del', 'moveFrom', 'commentReference', 'annotationRef', 'instrText', 'delInstrText'}


def mchr(n, name, default):
    pr = n.find(M + 'dPr')
    e = pr.find(M + name) if pr is not None else None
    return e.get(M + 'val', '') if e is not None else default


def text(n):
    if n is None:
        return ''
    t = n.tag.rsplit('}', 1)[-1]
    if t in SKIP or t.endswith('Pr') or t.endswith('PrChange'):
        return ''
    if t == 't':
        return n.text or ''
    if t == 'tab':
        return '\t'
    if t in {'br', 'cr'}:
        return ' '
    if t == 'noBreakHyphen':
        return '-'
    if n.tag == M + 'd':
        return mchr(n, 'begChr', '(') + ','.join(text(e) for e in n.findall(M + 'e')) + mchr(n, 'endChr', ')')
    if n.tag == M + 'sSub':
        return text(n.find(M + 'e')) + '_' + text(n.find(M + 'sub'))
    if n.tag == M + 'sSup':
        return text(n.find(M + 'e')) + '^' + text(n.find(M + 'sup'))
    if n.tag == M + 'f':
        return '(' + text(n.find(M + 'num')) + ')/(' + text(n.find(M + 'den')) + ')'
    return ''.join(text(c) for c in n)


def blips(n):
    t = n.tag.rsplit('}', 1)[-1]
    if t in {'del', 'moveFrom'}:
        return []
    out = [n.get(R + 'embed')] if n.tag == A + 'blip' and n.get(R + 'embed') else []
    for c in n:
        out += blips(c)
    return out


def convert(out, label, path):
    z = zipfile.ZipFile(path)
    rels = {r.get('Id'): r.get('Target') or '' for r in E.fromstring(z.read('word/_rels/document.xml.rels'))}
    xml = z.read('word/document.xml')
    body = E.fromstring(xml).find(W + 'body')
    if body is None:
        sys.exit(f'{path}: no document body')
    lines, seen = [], {}

    def figure(rid):
        part = 'word/' + rels[rid].lstrip('/').removeprefix('word/')
        if part not in seen:
            name = f'figures/{label}_image{len(seen) + 1:02d}{Path(part).suffix}'
            (out / name).write_bytes(z.read(part))
            seen[part] = name
        lines.append(f'![image]({seen[part]})')

    for n in body:
        if n.tag == W + 'p':
            s = text(n).strip()
            if s:
                lines.append(s)
            for rid in blips(n):
                figure(rid)
        elif n.tag == W + 'tbl':
            rows = [[' '.join(s for s in (text(p).strip() for p in c) if s).replace('|', '/')
                     for c in r.findall(W + 'tc')] for r in n.findall(W + 'tr')]
            for i, row in enumerate(rows):
                lines.append('| ' + ' | '.join(row) + ' |')
                if i == 0:
                    lines.append('|' + '---|' * len(row))
            for rid in blips(n):
                figure(rid)
    for note in ('footnotes', 'endnotes'):
        if f'word/{note}.xml' in z.namelist():
            ns = [text(f).strip() for f in E.fromstring(z.read(f'word/{note}.xml')) if text(f).strip()]
            if ns:
                lines += ['', f'{note.capitalize()}:'] + ns
    md = out / f'{label}.md'
    md.write_text('\n\n'.join(lines) + '\n')
    src = xml.decode('utf-8', 'replace')
    print(f'{label}: src={path} sha256={hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]} '
          f'bytes={md.stat().st_size} images={len(seen)} '
          f'noBreakHyphen={src.count("<w:noBreakHyphen")} omath={src.count("<m:oMath>") + src.count("<m:oMath ")} '
          f'tables={src.count("<w:tbl>")} ins={src.count("<w:ins ")} del={src.count("<w:del ")}')


def main(argv):
    if len(argv) < 3 or any('=' not in a for a in argv[2:]):
        sys.exit(__doc__)
    out = Path(argv[1])
    (out / 'figures').mkdir(parents=True, exist_ok=True)
    for arg in argv[2:]:
        label, path = arg.split('=', 1)
        convert(out, label, path)


if __name__ == '__main__':
    main(sys.argv)
