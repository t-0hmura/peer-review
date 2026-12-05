#!/usr/bin/env python3
"""peer-review: independent reviews -> fact check -> issue ledger (false positives out) -> editor.

usage:
  peer_review.py prepare OUT LABEL=FILE|DIR ... [--data archive.zip]
  peer_review.py run OUT [--venue NAME] [--panel opus,astra,carbon] [--restricted]
                 [--checker sol-high,opus] [--triage sol,opus] [--editor opus,sonnet,astra] [--force STAGE]
  peer_review.py round2 OUT2 --prev OUT LABEL=FILE|DIR ... --response FILE
                 [--data archive.zip] [--venue NAME] [--restricted] [--editor opus,sonnet,astra]
  peer_review.py status OUT

LABEL is the file name the reviewers see (manuscript, supporting_information, ...).
Any file or directory is given to the reviewers as it is, except a Word file, which is
converted to Markdown and figures. A PDF also gets its text in LABEL.txt when pdftotext
or the pypdf package is available.
A model is a name from MODELS (opus, fable, sonnet, haiku, astra, sol, sol-high, carbon,
neon) or a spec KIND:MODEL[:EFFORT] with KIND claude, codex or agy, for example
claude:claude-opus-5-5:max or agy:gemini-4-neon-high.
--panel lists the reviewer models; repeat a model for several independent runs
(opus,opus,astra). A reviewer that fails (out of quota, refused, empty answer) is replaced
by the next usable model, keeping the panel size; fewer than two finished reviews stops
the run. --restricted puts Sonnet in place of Opus and Fable everywhere, for manuscripts
that trip Claude's safety classifier. --checker, --triage and --editor give the models of
those stages in the order to try. Every stage skips outputs that already exist, so
rerunning `run` resumes; --force STAGE (review, check, ledger, editor) redoes that stage
and the later ones.

The CLIs are found on PATH; set PEER_REVIEW_CLAUDE, PEER_REVIEW_CODEX or PEER_REVIEW_AGY
to another command (it is split like a shell line) to change them.
"""
import argparse
import difflib
import json
import os
import shlex
import shutil
import string
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE.parent / 'templates'
PY = sys.executable

MODELS = {   # name: (CLI, model, effort); None leaves the effort to the model name or the CLI
    'opus': ('claude', 'claude-opus-5-5', 'max'),
    'fable': ('claude', 'claude-fable-5-2', 'max'),
    'sonnet': ('claude', 'claude-sonnet-5-5', 'max'),
    'haiku': ('claude', 'claude-haiku-5-5', 'high'),
    'astra': ('codex', 'gpt-6.2-astra', 'max'),
    'sol': ('codex', 'gpt-6.2-sol', 'xhigh'),
    'sol-high': ('codex', 'gpt-6.2-sol', 'high'),
    'carbon': ('agy', 'gemini-4-carbon-high', None),
    'neon': ('agy', 'gemini-4-neon-high', None),
}
FALLBACK = {
    'opus': ['sonnet', 'astra', 'carbon'],
    'fable': ['sonnet', 'astra', 'carbon'],
    'sonnet': ['astra', 'opus', 'carbon'],
    'astra': ['opus', 'sonnet', 'carbon'],
    'sol': ['astra', 'opus', 'sonnet'],
    'carbon': ['neon', 'astra', 'opus'],
    'neon': ['carbon', 'astra', 'opus'],
}
HOURS = {'claude': 3, 'codex': 3, 'agy': 1.5}
AGY_INLINE_LIMIT = 100_000   # bytes of manuscript text put into a Gemini prompt (one argument is at most 128 KiB)
MIN_BYTES = 1500             # a shorter answer is treated as a failure
STAGES = ['review', 'check', 'ledger', 'editor']
QUOTA_WORDS = ('usage limit', 'rate limit', 'quota', '429', 'too many requests')

lock = threading.Lock()
unusable = set()   # models out of quota or refused in this run


def log(msg):
    with lock:
        print(time.strftime('%H:%M:%S'), msg, flush=True)


def spec(m):
    if m in MODELS:
        return MODELS[m]
    parts = m.split(':')
    if len(parts) in (2, 3) and parts[0] in HOURS:
        return parts[0], parts[1], parts[2] if len(parts) == 3 else None
    sys.exit(f'unknown model {m}; use one of {",".join(MODELS)} or KIND:MODEL[:EFFORT]')


def restrict(m, restricted):
    """Sonnet in place of Opus and Fable with --restricted."""
    if not restricted:
        return m
    kind, model, _ = spec(m)
    return 'sonnet' if kind == 'claude' and ('opus' in model or 'fable' in model) else m


def cli(kind):
    return shlex.split(os.environ.get(f'PEER_REVIEW_{kind.upper()}', kind))


def codex_env():
    """A throwaway HOME and CODEX_HOME holding only the login, so the reviewer reads no
    personal instructions, skills, rules or config."""
    src = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
    tmp = Path(tempfile.mkdtemp(prefix='rv_codex_'))
    (tmp / 'home').mkdir()
    (tmp / 'codex_home').mkdir()
    if (src / 'auth.json').exists():
        (tmp / 'codex_home' / 'auth.json').symlink_to(src / 'auth.json')
    env = dict(os.environ, HOME=str(tmp / 'home'), CODEX_HOME=str(tmp / 'codex_home'))
    env.pop('CODEX_SQLITE_HOME', None)
    return env, tmp


def call(m, work, out, prompt, logf, inline=()):
    """Run one model on the prompt in the directory work, answer into out.
    Returns ok, quota, refused, other-model or failed."""
    kind, model, effort = spec(m)
    out = Path(out)
    if out.exists():
        keep_failed(out, time.strftime('prev%H%M%S'))
    env, cleanup, stdout_to = None, None, None
    if kind == 'claude':
        tools = 'Read,Glob,Grep'
        cmd = cli('claude') + ['-p', '--model', model, *(['--effort', effort] if effort else []),
                               '--output-format', 'json', '--no-session-persistence', '--safe-mode',
                               '--add-dir', str(work), '--tools', tools, '--allowedTools', tools,
                               '--permission-mode', 'dontAsk', prompt]
    elif kind == 'codex':
        env, cleanup = codex_env()
        cmd = cli('codex') + ['exec', '--ephemeral', '-s', 'read-only', '--ignore-user-config', '--ignore-rules',
                              '-c', 'project_doc_max_bytes=0', '--skip-git-repo-check', '-C', str(work), '-m', model,
                              *(['-c', f'model_reasoning_effort={effort}'] if effort else []), '-o', str(out), prompt]
    else:
        text, size = prompt, 0
        for f in inline:
            body = Path(work, f).read_text()
            size += len(body.encode())
            if size > AGY_INLINE_LIMIT:
                break
            text += f'\n\n=== {f} (full text below; no need to open the file) ===\n{body}'
        cmd = cli('agy') + ['--model', model, *(['--effort', effort] if effort else []), '-p', text]
        stdout_to = out
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=HOURS[kind] * 3600)
        rc, so, se = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        rc, so, se = 124, e.stdout or '', f'timeout after {HOURS[kind]} h'
    except FileNotFoundError as e:
        rc, so, se = 127, '', str(e)
    finally:
        if cleanup:
            shutil.rmtree(cleanup, ignore_errors=True)
    shown = cmd[:-1] if kind != 'agy' else cmd[:-1] + ['<prompt>']
    Path(logf).write_text(f'cmd: {shown}\nrc: {rc}\nsec: {time.time() - t0:.0f}\n'
                          f'stderr (tail):\n{se[-4000:] if isinstance(se, str) else se}\n')
    if kind == 'claude':
        Path(str(out) + '.json').write_text(so if isinstance(so, str) else '')
        try:
            d = json.loads(so)
            d = d[-1] if isinstance(d, list) else d
        except (ValueError, TypeError, IndexError):
            d = {}
        result = d.get('result') or ''
        if d.get('stop_reason') == 'refusal':
            return 'refused'
        out.write_text(result)
        used = list(d.get('modelUsage') or {})
        if used and not any(u == model or u.startswith(model) or model in u for u in used):
            Path(logf).write_text(Path(logf).read_text() + f'answered by {used}, not {model}\n')
            return 'other-model'   # the CLI silently answered with another model
    elif stdout_to is not None:
        out.write_text(so if isinstance(so, str) else '')
    if out.exists() and out.stat().st_size >= MIN_BYTES and rc == 0:
        return 'ok'
    blob = f'{so if isinstance(so, str) else ""}\n{se if isinstance(se, str) else ""}'.lower()
    if any(w in blob for w in QUOTA_WORDS):
        return 'quota'
    return 'failed'


def keep_failed(out, tag):
    out = Path(out)
    for f in (out, Path(str(out) + '.json')):
        if f.exists():
            f.rename(f.with_name(f.name.replace(out.stem, f'{out.stem}_{tag}', 1)))


def neutral_copy(out, extra=()):
    """The inputs plus the named answer files (src, path in the copy), in a fresh dir with a neutral name.
    Only finished answers go in: no logs, failed attempts or scratch files."""
    work = Path(tempfile.mkdtemp(prefix='rv_'))
    shutil.copytree(out / 'inputs', work, dirs_exist_ok=True)
    for src, rel in extra:
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, work / rel)
    return work


def finished_reviews(run):
    return [(Path(r['file']), 'reviews/' + Path(r['file']).name)
            for _, r in sorted(run.get('reviews', {}).items()) if r['status'] == 'ok']


def finished_checks(out, run):
    return [(out / 'checks' / f'{s}.md', f'checks/{s}.md')
            for s, r in sorted(run.get('checks', {}).items()) if r['status'] == 'ok']


def is_text(p):
    try:
        b = Path(p).read_bytes()
        b.decode('utf-8')
    except (OSError, UnicodeDecodeError):
        return False
    return b'\0' not in b


def pdf_text(src):
    """The text of a PDF with a marker per page, and the tool that made it; (None, None) when no tool can."""
    pages, tool = None, None
    if shutil.which('pdftotext'):
        r = subprocess.run(['pdftotext', '-layout', str(src), '-'], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            pages, tool = r.stdout.rstrip('\f\n').split('\f'), 'pdftotext'
    if pages is None:
        try:
            import pypdf
            pages, tool = [pg.extract_text() or '' for pg in pypdf.PdfReader(str(src)).pages], 'pypdf'
        except Exception:
            return None, None
    return '\n'.join(f'--- page {i + 1} ---\n{t}' for i, t in enumerate(pages)), tool


def bring(src, dest, label):
    """Copy a file or directory as it is into dest; a PDF also gets a text version.
    Returns the entry (label, file, text) and a line for the log."""
    if src.is_dir():
        shutil.copytree(src, dest / label, dirs_exist_ok=True)
        n = sum(1 for p in src.rglob('*') if p.is_file())
        return {'label': label, 'file': label, 'text': None}, f'{label}: copied the directory {src} files={n}'
    name = label + src.suffix
    shutil.copy(src, dest / name)
    if is_text(src):
        return {'label': label, 'file': name, 'text': name}, f'{label}: copied {src}'
    text, tool = pdf_text(src) if src.suffix.lower() == '.pdf' else (None, None)
    if text:
        (dest / f'{label}.txt').write_text(text)
        return ({'label': label, 'file': name, 'text': f'{label}.txt'},
                f'{label}: copied {src}; text from {tool} in {label}.txt, pages={text.count("--- page ")} '
                f'(equations, tables and figures may be garbled there; the reviewers also get the original)')
    return ({'label': label, 'file': name, 'text': None},
            f'{label}: copied {src} as it is; no text version, so a reviewer that takes only text (Gemini) will not see it')


def manifest(out):
    """The inputs as prepare recorded them; for a run made before prepare.json, the Markdown files."""
    f = out / 'prepare.json'
    if f.exists():
        return json.loads(f.read_text())
    return [{'label': p.stem, 'file': p.name, 'text': p.name} for p in sorted((out / 'inputs').glob('*.md'))]


def text_units(out):
    """label (or label/path in a directory input) -> its text file under inputs/."""
    units = {}
    for e in manifest(out):
        if e['text']:
            units[e['label']] = e['text']
            continue
        d = out / 'inputs' / e['file']
        if d.is_dir():
            for p in sorted(d.rglob('*')):
                if p.is_file() and is_text(p):
                    units[f"{e['label']}/{p.relative_to(d)}"] = str(p.relative_to(out / 'inputs'))
    return units


def input_files(out):
    """The text of the inputs, put into the prompt of a reviewer that takes only text (Gemini)."""
    return list(text_units(out).values())


def shown(out, e):
    if (out / 'inputs' / e['file']).is_dir():
        return f"the directory {e['file']}/"
    return e['file'] if e['text'] in (None, e['file']) else f"{e['file']} (its text, extracted automatically, is in {e['text']})"


def files_phrase(out):
    parts = [shown(out, e) for e in manifest(out)]
    if (out / 'inputs' / 'figures').exists():
        parts.append('the figures in figures/')
    if (out / 'inputs' / 'data').exists():
        parts.append('the supporting data archive unpacked in data/ (listing in data_listing.txt)')
    return ', '.join(parts)


def review_prompt(out, venue):
    desc = {'manuscript': 'the manuscript is {}', 'supporting_information': 'the Supporting Information is {}'}
    bits = [desc.get(e['label'], '{} is also supplied').format(shown(out, e)) for e in manifest(out)]
    if (out / 'inputs' / 'figures').exists():
        bits.append('the figures are in the figures/ directory')
    if (out / 'inputs' / 'data').exists():
        bits.append('the supporting data archive is unpacked in data/')
    head = f'Please review this manuscript as a reviewer for the journal {venue}.' if venue else \
        'Please review this manuscript as a peer reviewer.'
    body = '; '.join(bits)
    return f'{head} {body[0].upper() + body[1:]}.'


def fill(name, **kw):
    return string.Template((TEMPLATES / name).read_text()).substitute(**kw)


# ---------------------------------------------------------------- prepare

def prepare(out, docs, data):
    inp = out / 'inputs'
    inp.mkdir(parents=True, exist_ok=True)
    lines, entries = [], []
    for arg in docs:
        if '=' not in arg:
            sys.exit(f'{arg}: give LABEL=file')
        label, path = arg.split('=', 1)
        src = Path(path)
        if not src.exists():
            sys.exit(f'{src}: not found')
        if src.suffix.lower() == '.docx':
            r = subprocess.run([PY, str(HERE / 'docx2md.py'), str(inp), f'{label}={src}'], capture_output=True, text=True)
            if r.returncode:
                sys.exit(r.stderr)
            entries.append({'label': label, 'file': f'{label}.md', 'text': f'{label}.md'})
            lines.append(r.stdout.strip())
        else:
            e, line = bring(src, inp, label)
            entries.append(e)
            lines.append(line)
    (out / 'prepare.json').write_text(json.dumps(entries, indent=1, ensure_ascii=False))
    if data:
        with zipfile.ZipFile(data) as z:
            z.extractall(inp / 'data')
            names = z.namelist()
        (inp / 'data_listing.txt').write_text('\n'.join(names) + '\n')
        lines.append(f'data: {data} files={len(names)}')
    (out / 'prepare.log').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print(f'prepare: out={out} files={",".join(e["file"] for e in entries)} — compare converted and extracted '
          f'text with the originals (the counts above: hyphens, equations, figures, tables) before running the reviewers')


# ---------------------------------------------------------------- stages

def load_run(out):
    f = out / 'run.json'
    return json.loads(f.read_text()) if f.exists() else {}


def save_run(out, run):
    (out / 'run.json').write_text(json.dumps(run, indent=1, ensure_ascii=False))


def stage_review(out, run, panel, restricted, venue, force):
    (out / 'reviews').mkdir(exist_ok=True)
    (out / 'logs').mkdir(exist_ok=True)
    for m in panel:
        spec(m)
    prompt = review_prompt(out, venue)
    run['review_prompt'] = prompt
    slots = [(f'r{i + 1}', m) for i, m in enumerate(panel)]
    work = neutral_copy(out)
    run['review_workdir'] = str(work)
    inline = input_files(out)
    results = run.setdefault('reviews', {})

    def one(slot, model):
        done = results.get(slot, {})
        if done.get('status') == 'ok' and Path(done['file']).exists() and not force:
            return
        tried = []
        m = restrict(model, restricted)
        while m:
            tried.append(m)
            outf = out / 'reviews' / f'{slot}_{m.replace(":", "_")}.md'
            if outf.exists() and outf.stat().st_size >= MIN_BYTES and not force:
                results[slot] = {'requested': model, 'model': m, 'status': 'ok', 'file': str(outf), 'tried': tried}
                log(f'review {slot}: {m} kept the existing answer')
                return
            log(f'review {slot}: {m} start')
            st = call(m, work, outf, prompt, out / 'logs' / f'review_{slot}_{m.replace(":", "_")}.log', inline)
            log(f'review {slot}: {m} {st}')
            if st == 'ok':
                results[slot] = {'requested': model, 'model': m, 'status': 'ok', 'file': str(outf), 'tried': tried}
                return
            keep_failed(outf, st)
            with lock:
                unusable.add(m)   # a model that failed once is not tried again in this run
            nxt = FALLBACK.get(m) or [x for x in panel if x != m]
            m = next((restrict(c, restricted) for c in nxt
                      if restrict(c, restricted) not in unusable and restrict(c, restricted) not in tried), None)
        results[slot] = {'requested': model, 'model': None, 'status': 'failed', 'tried': tried}

    with ThreadPoolExecutor(len(slots)) as ex:
        list(ex.map(lambda s: one(*s), slots))
    save_run(out, run)
    ok = [s for s, r in results.items() if r['status'] == 'ok']
    if len(ok) < 2:
        log(f'review: only {len(ok)} finished review(s); the panel needs at least two')
        sys.exit(2)
    return ok


def chain_call(out, chain, work, outf, prompt, logname, restricted):
    """Try the models of the chain in order; return (status, model)."""
    tried = []
    for m in chain:
        m = restrict(m, restricted)
        if m in unusable or m in tried:
            continue
        tried.append(m)
        st = call(m, work, outf, prompt, out / 'logs' / f'{logname}_{m.replace(":", "_")}.log')
        log(f'{logname}: {m} {st}')
        if st == 'ok':
            return st, m
        keep_failed(outf, st)
        if st in ('quota', 'refused'):
            with lock:
                unusable.add(m)
    return 'failed', None


def stage_check(out, run, chain, restricted, force):
    (out / 'checks').mkdir(exist_ok=True)
    work = neutral_copy(out, finished_reviews(run))
    oks = {s: r for s, r in run['reviews'].items() if r['status'] == 'ok'}
    files = files_phrase(out)

    def one(slot):
        outf = out / 'checks' / f'{slot}.md'
        if outf.exists() and outf.stat().st_size >= MIN_BYTES and not force:
            run.setdefault('checks', {}).setdefault(slot, {'status': 'ok', 'worker': 'kept'})
            return
        review = 'reviews/' + Path(oks[slot]['file']).name
        prompt = fill('factcheck.md', files=files, review=review, prefix=slot.upper() + '-')
        log(f'check {slot}: start')
        st, who = chain_call(out, chain, work, outf, prompt, f'check_{slot}', restricted)
        run.setdefault('checks', {})[slot] = {'status': st, 'worker': who}

    with ThreadPoolExecutor(len(oks)) as ex:
        list(ex.map(one, oks))
    save_run(out, run)


def stage_ledger(out, run, chain, restricted, force):
    outf = out / 'ledger.md'
    if outf.exists() and outf.stat().st_size >= MIN_BYTES and not force:
        return
    work = neutral_copy(out, finished_reviews(run) + finished_checks(out, run))
    prompt = fill('ledger.md', files=files_phrase(out))
    log('ledger: start')
    st, who = chain_call(out, chain, work, outf, prompt, 'ledger', restricted)
    run['ledger'] = {'status': st, 'worker': who}
    save_run(out, run)
    if st != 'ok':
        sys.exit(2)


def stage_editor(out, run, chain, venue, restricted, force):
    outf = out / 'decision.md'
    if outf.exists() and outf.stat().st_size >= MIN_BYTES and not force:
        return
    work = neutral_copy(out, finished_reviews(run) + finished_checks(out, run) + [(out / 'ledger.md', 'ledger.md')])
    prompt = fill('editor.md', files=files_phrase(out), venue_clause=f' for {venue}' if venue else '')
    st, who = chain_call(out, chain, work, outf, prompt, 'decision', restricted)
    run['editor'] = {'status': st, 'model': who}
    save_run(out, run)


def tail_value(path, key):
    if not Path(path).exists():
        return None
    for line in reversed(Path(path).read_text().splitlines()):
        if line.strip().strip('`*').startswith(key + ':'):
            return line.split(':', 1)[1].strip().strip('`*')
    return None


def summary(out):
    run = load_run(out)
    revs = run.get('reviews', {})
    panel = ','.join(f"{s}={r.get('model') or 'failed'}" for s, r in sorted(revs.items()))
    print(f"peer-review: out={out} reviews={panel} issues=[{tail_value(out / 'ledger.md', 'ISSUES') or '-'}] "
          f"decision={tail_value(out / 'decision.md', 'DECISION') or '-'} "
          f"required={tail_value(out / 'decision.md', 'REQUIRED') or '-'}")


def cmd_run(a):
    out = Path(a.out).resolve()
    if not (out / 'inputs').exists():
        sys.exit(f'{out}/inputs is missing; run prepare first')
    run = load_run(out)
    run.update({'venue': a.venue, 'panel': a.panel, 'restricted': a.restricted,
                'checker': a.checker, 'triage': a.triage, 'editor_chain': a.editor})
    force_from = STAGES.index(a.force) if a.force else len(STAGES)
    f = {s: i >= force_from for i, s in enumerate(STAGES)}
    stage_review(out, run, a.panel.split(','), a.restricted, a.venue, f['review'])
    stage_check(out, run, a.checker.split(','), a.restricted, f['check'])
    stage_ledger(out, run, a.triage.split(','), a.restricted, f['ledger'])
    stage_editor(out, run, a.editor.split(','), a.venue, a.restricted, f['editor'])
    summary(out)


def cmd_round2(a):
    out, prev = Path(a.out).resolve(), Path(a.prev).resolve()
    if not (prev / 'decision.md').exists():
        sys.exit(f'{prev}/decision.md is missing')
    prepare(out, a.docs, a.data)
    resp = Path(a.response)
    if not resp.exists():
        sys.exit(f'{resp}: not found')
    rdir = out / 'response'
    shutil.rmtree(rdir, ignore_errors=True)
    rdir.mkdir()
    if resp.suffix.lower() == '.docx':
        tmp = Path(tempfile.mkdtemp(prefix='rv_resp_'))
        subprocess.run([PY, str(HERE / 'docx2md.py'), str(tmp), f'response={resp}'], check=True)
        shutil.copy(tmp / 'response.md', rdir / 'response.md')
        r_entry = {'label': 'response', 'file': 'response.md', 'text': 'response.md'}
    else:
        r_entry, line = bring(resp, rdir, 'response')
        print(line)
    diff = []
    old_u, new_u = text_units(prev), text_units(out)
    for key, new_t in new_u.items():
        old_t = old_u.get(key)
        a_lines = (prev / 'inputs' / old_t).read_text().splitlines() if old_t else []
        diff += difflib.unified_diff(a_lines, (out / 'inputs' / new_t).read_text().splitlines(),
                                     f'previous/{old_t or new_t}', f'revised/{new_t}', lineterm='')
    diff += [f'# {e["file"]}: no text version, compare it with the previous version directly'
             for e in manifest(out) if not e['text'] and not (out / 'inputs' / e['file']).is_dir()]
    (out / 'changes.diff').write_text('\n'.join(diff) + '\n')
    shutil.copy(prev / 'decision.md', out / 'previous_decision.md')
    (out / 'logs').mkdir(exist_ok=True)
    work = neutral_copy(out)
    for f in ('changes.diff', 'previous_decision.md'):
        shutil.copy(out / f, work / f)
    shutil.copytree(rdir, work, dirs_exist_ok=True)
    response = r_entry['file'] if r_entry['text'] in (None, r_entry['file']) else \
        f"{r_entry['file']} (its text, extracted automatically, is in {r_entry['text']})"
    prompt = fill('round2.md', files=files_phrase(out), response=response,
                  venue_clause=f' for {a.venue}' if a.venue else '')
    run = {'round': 2, 'previous': str(prev), 'venue': a.venue, 'restricted': a.restricted}
    st, who = chain_call(out, a.editor.split(','), work, out / 'decision.md', prompt, 'decision', a.restricted)
    run['editor'] = {'status': st, 'model': who}
    save_run(out, run)
    summary(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('prepare')
    p.add_argument('out')
    p.add_argument('docs', nargs='+')
    p.add_argument('--data')
    p = sub.add_parser('run')
    p.add_argument('out')
    p.add_argument('--venue', default='')
    p.add_argument('--panel', default='opus,astra,carbon')
    p.add_argument('--checker', default='sol-high,opus')
    p.add_argument('--triage', default='sol,opus')
    p.add_argument('--editor', default='opus,sonnet,astra')
    p.add_argument('--restricted', action='store_true')
    p.add_argument('--force', choices=STAGES)
    p = sub.add_parser('round2')
    p.add_argument('out')
    p.add_argument('docs', nargs='+')
    p.add_argument('--prev', required=True)
    p.add_argument('--response', required=True)
    p.add_argument('--data')
    p.add_argument('--venue', default='')
    p.add_argument('--editor', default='opus,sonnet,astra')
    p.add_argument('--restricted', action='store_true')
    p = sub.add_parser('status')
    p.add_argument('out')
    a = ap.parse_args()
    if a.cmd == 'prepare':
        prepare(Path(a.out).resolve(), a.docs, a.data)
    elif a.cmd == 'run':
        cmd_run(a)
    elif a.cmd == 'round2':
        cmd_round2(a)
    else:
        summary(Path(a.out).resolve())


if __name__ == '__main__':
    main()
