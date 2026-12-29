#!/usr/bin/env python3
"""whisper.cpp 中日越混合 SRT：逐段语言检测、循环错误重试、补录与校对保护。

混合模式优先在静音处切分，独立识别每段，不重叠；固定语言模式仍整段识别。
已有 SRT 默认不修改手工校对过的字幕；去重必须显式使用 --fix-srt。
依赖系统命令 ffmpeg、ffprobe、whisper-cli；不需要 Python 第三方包或虚拟环境。
"""

import argparse
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unicodedata

MODEL = Path('/Users/ttl/Library/Caches/Buzz/models/models--ggerganov--whisper.cpp/snapshots/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-large-v3-turbo.bin')
MEDIA_SUFFIXES = {'.mp4', '.webm', '.m4a', '.mp3', '.wav', '.aac', '.flac', '.ogg', '.opus', '.mov', '.mkv'}
MIXED_LANGUAGES = {'zh', 'ja', 'vi', '?'}
TIME_RE = re.compile(r'^\s*(\d{2,}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{2,}:\d{2}:\d{2}[,.]\d{3})(?:\s+.*)?$')

@dataclass
class Cue:
    start: float
    end: float
    text: str


def seconds(value):
    parts = str(value).replace(',', '.').split(':')
    if not (1 <= len(parts) <= 3):
        raise ValueError(f'时间格式错误: {value}')
    return sum(float(part) * (60 ** i) for i, part in enumerate(reversed(parts)))


def stamp(value):
    n = max(0, round(value * 1000))
    h, n = divmod(n, 3600000)
    m, n = divmod(n, 60000)
    s, n = divmod(n, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{n:03d}'


def read_srt(path, *, generated=False):
    # Whisper 偶尔会输出不完整的 UTF-8 字符。仅对新生成的字幕容错，
    # 已有字幕仍严格解码，避免在补录时无声改坏手工校对的文字。
    raw = path.read_bytes()
    try:
        data = raw.decode('utf-8-sig')
    except UnicodeDecodeError as exc:
        if not generated:
            raise
        data = raw.decode('utf-8-sig', errors='replace')
        print(f'  ⚠️ Whisper 新字幕存在无效 UTF-8（字节位置 {exc.start}）；'
              f'已用替换字符 � 标记，请校对该处。', flush=True)
    data = data.replace('\r\n', '\n').strip()
    if not data:
        return []
    cues = []
    for block in re.split(r'\n\s*\n', data):
        lines = block.splitlines()
        idx = next((i for i, line in enumerate(lines[:2]) if '-->' in line), None)
        if idx is None:
            raise ValueError(f'SRT 中存在无法解析的条目: {path}\n{block[:120]}')
        match = TIME_RE.match(lines[idx])
        if not match:
            raise ValueError(f'无效时间轴: {path}\n{lines[idx]}')
        start, end = map(seconds, match.groups())
        if end < start:
            raise ValueError(f'时间轴起止颠倒: {path}\n{lines[idx]}')
        cues.append(Cue(start, end, '\n'.join(lines[idx+1:]).strip()))
    return cues


def write_srt(path, cues):
    content = '\n\n'.join(
        f'{i}\n{stamp(c.start)} --> {stamp(c.end)}\n{c.text}'
        for i, c in enumerate(sorted(cues, key=lambda c: (c.start, c.end)), 1)
    )
    with tempfile.NamedTemporaryFile('w', encoding='utf-8-sig', dir=path.parent,
                                     prefix='.srt_', suffix='.tmp', delete=False) as f:
        temp = Path(f.name)
        f.write(content + ('\n' if content else ''))
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def video_duration(video):
    raw = subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
        '-of', 'default=noprint_wrappers=1:nokey=1', str(video)
    ], text=True).strip()
    return float(raw)


LANG_RE = re.compile(r'auto-detected language:\s*([a-z-]+)(?:\s*\(p\s*=\s*([0-9.]+)\))?', re.I)


def extract_audio(video, start, end, wav):
    subprocess.run([
        'ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
        '-ss', f'{start:.3f}', '-i', str(video), '-t', f'{end-start:.3f}',
        '-vn', '-ar', '16000', '-ac', '1', '-c:a', 'pcm_s16le', str(wav)
    ], check=True)


def silence_intervals(wav, duration, args):
    run = subprocess.run([
        'ffmpeg', '-hide_banner', '-nostats', '-i', str(wav),
        '-af', f'silencedetect=noise={args.silence_db}dB:d={args.silence_min}',
        '-f', 'null', '-'
    ], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        encoding='utf-8', errors='replace', check=True)
    ranges, start = [], None
    for kind, val in re.findall(r'silence_(start|end):\s*(-?[0-9.]+)', run.stderr):
        val = min(duration, max(0.0, float(val)))
        if kind == 'start':
            start = val
        elif start is not None:
            if val > start:
                ranges.append((start, val))
            start = None
    if start is not None and start < duration:
        ranges.append((start, duration))
    return ranges


def plan_windows(duration, silences, target=7.0, maximum=11.0):
    # 在静音中心切分；保留所有音频，每个时刻至多属于一个窗口。
    # 选择最接近目标长度的停顿，不为语言检测强行制造重叠边界。
    cuts = [(a+b)/2 for a,b in silences if b-a >= 0.15]
    windows, pos = [], 0.0
    while duration-pos > maximum:
        choices = [c for c in cuts if pos+2.0 <= c <= pos+maximum]
        end = min(choices, key=lambda c: abs(c-pos-target)) if choices else pos+maximum
        windows.append((pos, end, not bool(choices)))
        pos = end
    if duration-pos > 0.001:
        windows.append((pos, duration, False))
    return windows


def is_silent(start, end, silences):
    return any(a <= start+0.015 and b >= end-0.015 for a,b in silences)


def loop_reason(text):
    # 仅抓明显异常，不以语言字形或重复单词判断口语是否正确。
    norm = ''.join(c for c in text if c.isalnum())
    if re.search(r'(.)\1{9,}', norm):
        return '单字连续重复至少10次'
    for size in range(2, min(36, len(norm)//4)+1):
        if re.search(r'(.{' + str(size) + r'})\1{3,}', norm):
            return '短语连续重复至少4次'
    if '\ufffd' in text:
        return '无效UTF-8字符'
    return ''


def decode_audio(wav, start, end, args, tmpdir, language):
    out = tmpdir / 'result'
    srt = out.with_suffix('.srt')
    srt.unlink(missing_ok=True)
    cmd = ['whisper-cli', '-m', str(args.model), '-f', str(wav),
           '-l', language, '-osrt', '-of', str(out), '-mc', '0', '-nf', '-sns']
    if args.vad_model:
        cmd += ['--vad', '-vm', str(args.vad_model)]
    run = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                         encoding='utf-8', errors='replace')
    if run.returncode != 0:
        raise RuntimeError(f'whisper-cli 执行失败:\n{run.stderr[-1500:]}')
    if re.search(r'unknown argument|failed to (?:auto-detect|initialize|load)', run.stderr, re.I):
        raise RuntimeError(f'whisper-cli 执行异常:\n{run.stderr[-1500:]}')
    match = LANG_RE.search(run.stderr)
    detected = match.group(1).lower() if match else (language if language != 'auto' else '?')
    prob = float(match.group(2)) if match and match.group(2) else None
    result = []
    if srt.exists() and srt.stat().st_size:
        for c in read_srt(srt, generated=True):
            x, y = max(start, start+c.start), min(end, start+c.end)
            if y > x+0.03 and c.text.strip():
                result.append(Cue(x, y, unicodedata.normalize('NFC', c.text) if detected == 'vi' else c.text))
    return sorted(result, key=lambda c: (c.start, c.end)), detected, prob


def language_log(args, start, end, detected, prob, note=''):
    confidence = '?' if prob is None else f'{prob:.2f}'
    line = f'{stamp(start)} --> {stamp(end)} | {detected} | p={confidence} | {note}'
    args.language_log.append(line)
    print('    '+line, flush=True)


def mixed_window(source, base, a, b, silences, args, tmpdir, depth=0):
    if b-a < 0.05 or is_silent(a, b, silences):
        return []
    wav = tmpdir / 'window.wav'
    extract_audio(source, a, b, wav)
    cues, detected, prob = decode_audio(wav, base+a, base+b, args, tmpdir, 'auto')
    bad = [c for c in cues if loop_reason(c.text)]
    joined_bad = loop_reason(''.join(c.text for c in cues)) if cues else ''
    low = prob is not None and prob < args.language_confidence
    unexpected = detected not in MIXED_LANGUAGES
    # 语言信心不足或循环时再细分；不凭汉字/假名比例强制切换。
    if (bad or joined_bad or low or unexpected or not cues) and depth < 2 and b-a >= 4.0:
        middle = (a+b)/2
        candidates = [(x+y)/2 for x,y in silences if a+1.5 <= (x+y)/2 <= b-1.5]
        cut = min(candidates, key=lambda x: abs(x-middle)) if candidates else middle
        reason = joined_bad or ('识别结果为空' if not cues else '语言不确定或循环异常')
        language_log(args, base+a, base+b, detected, prob, '重新细分: '+reason)
        return (mixed_window(source, base, a, cut, silences, args, tmpdir, depth+1) +
                mixed_window(source, base, cut, b, silences, args, tmpdir, depth+1))
    note = '需要复听语言' if low or unexpected or detected == '?' else ''
    if not cues:
        note = '非静音区间无字幕，可能是背景声，请复听'
    if bad or joined_bad:
        note = (note+'; ' if note else '')+'存在循环/编码异常，保留原识别并标记'
        for c in bad:
            c.text = '[需复听] '+c.text
        if joined_bad and not bad and cues:
            cues[0].text = '[需复听] '+cues[0].text
    language_log(args, base+a, base+b, detected, prob, note or '正常')
    return cues


def transcribe_interval(video, start, end, args, tmpdir):
    if end-start < 0.05:
        return []
    wav = tmpdir / 'audio.wav'
    extract_audio(video, start, end, wav)
    if args.language != 'mixed':
        print(f'    识别 {stamp(start)} → {stamp(end)}（{args.language}，整段识别）', flush=True)
        cues, detected, prob = decode_audio(wav, start, end, args, tmpdir, args.language)
        language_log(args, start, end, detected, prob, '整段模式')
        return cues
    duration = min(end-start, video_duration(wav))
    silences = silence_intervals(wav, duration, args)
    windows = plan_windows(duration, silences, args.mixed_target, args.mixed_max)
    print(f'    中日越混合模式: {len(windows)} 段，逐段独立检测语言', flush=True)
    result = []
    for a,b,hard in windows:
        if hard:
            print(f'    提示: {stamp(start+b)} 附近没有合适停顿，可能切到词中，请复听', flush=True)
            language_log(args, start+a, start+b, '-', None, '无合适静音边界，强制切分')
        result.extend(mixed_window(wav, start, a, b, silences, args, tmpdir))
    return sorted(result, key=lambda c: (c.start,c.end))


def write_language_report(target, args):
    if args.language_log:
        path = target.with_name(target.stem+'.language_report.txt')
        path.write_text('语言检测记录（p 是语言识别概率，不是文字准确率）\n' +
                        '重试记录可能覆盖相同时间；最终字幕以 SRT 为准。\n\n' +
                        '\n'.join(args.language_log)+'\n', encoding='utf-8-sig')
        print(f'  语言记录: {path.name}')


def normalized_chars_with_positions(value):
    """忽略标点/空白来比较；保留字符位置以便安全删除原文中的重复后缀。"""
    chars, positions = [], []
    for idx, ch in enumerate(value):
        if ch.isalnum():
            chars.append(ch.casefold())
            positions.append(idx)
    return ''.join(chars), positions


def find_overlaps(cues, min_chars=6, max_gap=1.5):
    """仅检查紧邻字幕前条后缀 == 后条前缀，不靠语义猜测。"""
    findings = []
    for i in range(len(cues) - 1):
        a, b = cues[i], cues[i+1]
        if b.start < a.start or b.start - a.end > max_gap:
            continue
        if not a.text.strip() or not b.text.strip():
            continue
        norm_a, pos_a = normalized_chars_with_positions(a.text)
        norm_b, pos_b = normalized_chars_with_positions(b.text)
        nmax = min(len(norm_a), len(norm_b))
        common = next((n for n in range(nmax, min_chars-1, -1)
                       if norm_a.endswith(norm_b[:n])), 0)
        if common:
            # 从前一条删掉这段后缀，其余位置不动；若前一条将全空，交给人工处理。
            start_idx = pos_a[len(norm_a) - common]
            retained = a.text[:start_idx].rstrip()
            # 自动模式非常保守；常见的连续口头重复不应被自动消除。
            auto_safe = common >= 10 and len(normalized_chars_with_positions(retained)[0]) >= 3
            findings.append({
                'i': i, 'j': i+1, 'n': common,
                'phrase': a.text[start_idx:].strip(),
                'old_a': a.text, 'b': b.text, 'new_a': retained,
                'auto_safe': auto_safe,
            })
    return findings


def write_overlap_report(srt, cues, findings):
    report = srt.with_name(srt.stem + '.overlap_report.txt')
    lines = [f'文件: {srt.name}', f'字幕条数: {len(cues)}',
             f'疑似相邻重复: {len(findings)} 处',
             '说明: 这是基于文字的检测，不能代替音频复听。',
             '推荐只删除前一条中提前出现的重复后缀；实际时间点请以视频为准。', '']
    for f in findings:
        a, b = cues[f['i']], cues[f['j']]
        lines.extend([
            f"#{f['i']+1} / #{f['j']+1}  {stamp(a.start)} → {stamp(b.end)}",
            f"重叠文字({f['n']}字): {f['phrase']}",
            f"前条: {f['old_a']}",
            f"后条: {f['b']}",
            f"建议前条: {f['new_a'] or '[整条重复，必须人工核对]'}",
            f"可自动修订: {'是' if f['auto_safe'] else '否，需要复听'}", ''
        ])
    if findings:
        report.write_text('\n'.join(lines), encoding='utf-8-sig')
        print(f'  ⚠️ 发现 {len(findings)} 处疑似跨字幕重复，详见: {report.name}')
    else:
        print('  未发现明显的相邻字幕文字重叠')
    return report if findings else None


def check_or_fix_srt(path, do_fix=False):
    if not path.is_file():
        raise FileNotFoundError(path)
    cues = read_srt(path)
    findings = find_overlaps(cues)
    write_overlap_report(path, cues, findings)
    if not do_fix:
        print('  仅检查：原 SRT 完全未改动')
        return
    # 对低置信度内容不自动删除；以新文件输出，绝不覆盖原字幕。
    revised = [Cue(c.start, c.end, c.text) for c in cues]
    repaired = 0
    for f in findings:
        if f['auto_safe']:
            revised[f['i']].text = f['new_a']
            repaired += 1
    target = path.with_name(path.stem + '.dedup.srt')
    if target.resolve() == path.resolve():
        raise ValueError('输出文件与输入文件相同')
    if target.exists():
        raise FileExistsError(f'修复输出文件已经存在，为安全起见不覆盖: {target}')
    write_srt(target, revised)
    print(f'  已生成: {target.name}（保守修复 {repaired} 处，其余保持不变；时间码不动）')
    print('  注意：文字去重≠语音时间校准。正式压制前请复听报告中的位置。')


def join_fragments(cues, language):
    parts = [c.text.strip() for c in cues if c.text.strip()]
    if language not in ('zh', 'ja', 'mixed'):
        return ' '.join(parts)
    if language != 'mixed':
        return ''.join(parts)
    result = ''
    for part in parts:
        if (result and part and
                (unicodedata.name(result[-1], '').startswith('LATIN ') or result[-1] in ',.!?;:') and
                unicodedata.name(part[0], '').startswith('LATIN ')):
            result += ' '
        result += part
    return result


def process(video, args):
    args.language_log = []
    total = video_duration(video)
    srt = video.with_suffix('.srt')
    with tempfile.TemporaryDirectory(prefix='whisper_repair_') as d:
        tmpdir = Path(d)
        if args.start is not None or args.end is not None:
            a = seconds(args.start) if args.start is not None else 0.0
            b = seconds(args.end) if args.end is not None else total
            if not (0 <= a < b <= total + 0.1):
                raise ValueError(f'指定区间超出视频时长: {stamp(total)}')
            print(f'\n{video.name}: 仅识别指定区间（不会触碰原字幕）')
            cues = transcribe_interval(video, a, min(b, total), args, tmpdir)
            target = video.with_name(f'{video.stem}.range_{round(a*1000)}-{round(b*1000)}.srt')
            write_srt(target, cues)
            write_overlap_report(target, cues, find_overlaps(cues))
            write_language_report(target, args)
            print(f'  已保存: {target.name}')
            return
        if args.retranscribe:
            target = video.with_name(video.stem + f'.{args.language}.srt')
            if target.exists():
                raise FileExistsError(f'重识别输出已存在，为避免覆盖请先改名: {target}')
            print(f'\n{video.name}: 重新识别，另存 {target.name}')
            cues = transcribe_interval(video, 0, total, args, tmpdir)
            write_srt(target, cues)
            write_overlap_report(target, cues, find_overlaps(cues))
            write_language_report(target, args)
            return
        old = read_srt(srt) if srt.exists() else []
        if not srt.exists():
            print(f'\n{video.name}: 首次完整识别')
            cues = transcribe_interval(video, 0, total, args, tmpdir)
        else:
            print(f'\n{video.name}: 检查已有 SRT（{len(old)} 条）')
            cues = [Cue(c.start, c.end, c.text) for c in old]
            filled = 0
            for i, c in enumerate(cues):
                if c.text.strip() or c.end <= c.start:
                    continue
                print(f'  补空白条目 #{i+1}: {stamp(c.start)} → {stamp(c.end)}')
                fresh = transcribe_interval(video, max(0, c.start), min(total, c.end), args, tmpdir)
                if fresh:
                    # 越南语等以空格分词的语言不能直接拼接字幕片段。
                    # 中日语维持原有拼接方式；混合模式在拉丁字母边界补空格。
                    cues[i].text = join_fragments(fresh, args.language)
                    filled += 1
            print(f'  已补空白条目: {filled}')
            last = min(total, max((c.end for c in old), default=0))
            gap = total - last
            if gap >= args.tail_min:
                print(f'  发现结尾缺失 {gap:.1f} 秒，从 {stamp(last)} 补录')
                cues.extend(transcribe_interval(video, last, total, args, tmpdir))
            if cues == old:
                # 即使没有新增，也检查已存在的相邻文字重复。
                write_overlap_report(srt, old, find_overlaps(old))
                print('  没有新增字幕；原 SRT 保持不变')
                return
            backup = srt.with_name(srt.name + '.bak.' + datetime.now().strftime('%Y%m%d_%H%M%S'))
            shutil.copy2(srt, backup)
            print(f'  已备份: {backup.name}')
        write_srt(srt, cues)
        write_overlap_report(srt, cues, find_overlaps(cues))
        write_language_report(srt, args)
        print(f'  完成: {srt.name}（{len(cues)} 条）')


def main():
    p = argparse.ArgumentParser(description='whisper.cpp 中日越字幕识别／检测相邻文字重复')
    p.add_argument('videos', nargs='*', type=Path, help='音频或视频路径；不写则处理当前目录的支持格式媒体文件')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--check-srt', type=Path, help='仅检查现有 SRT 是否有跨字幕重复，不需要视频')
    mode.add_argument('--fix-srt', type=Path, help='保守修复明显重复，另存 *.dedup.srt，不修改原 SRT')
    p.add_argument('--start', help='可选时间区间开始，如 12:30 或 01:12:30')
    p.add_argument('--end', help='可选时间区间结束')
    p.add_argument('--tail-min', type=float, default=15, help='至少缺失多少秒才补尾部（默认15）')
    p.add_argument('--language', default='mixed', help='默认 mixed（中日越逐段检测）；vi=越南语，ja=日语，zh=中文，auto=整段自动检测')
    p.add_argument('--retranscribe', action='store_true', help='完整重新识别，另存 .mixed.srt 等，不覆盖已有字幕')
    p.add_argument('--mixed-target', type=float, default=7.0, help='混合模式目标段长（秒，默认7）')
    p.add_argument('--mixed-max', type=float, default=11.0, help='混合模式最长段长（秒，默认11）')
    p.add_argument('--silence-db', type=float, default=-35, help='静音阈值 dB（默认-35）')
    p.add_argument('--silence-min', type=float, default=0.25, help='最短静音秒数（默认0.25）')
    p.add_argument('--language-confidence', type=float, default=0.65, help='语言检测低于此概率时尝试重新细分（默认0.65）')
    p.add_argument('--model', type=Path, default=MODEL)
    p.add_argument('--vad-model', type=Path, help='可选 Silero VAD ggml 模型路径')
    # 保留旧参数名，以免用户之前的启动命令报错，但不再切固定长度的音频片段。
    p.add_argument('--chunk', type=float, default=None, help='已弃用：新版不按固定秒数切片')
    p.add_argument('--pad', type=float, default=None, help='已弃用：新版不补边重叠识别')
    args = p.parse_args()
    if args.check_srt or args.fix_srt:
        check_or_fix_srt(args.check_srt or args.fix_srt, do_fix=bool(args.fix_srt))
        return
    if args.retranscribe and (args.start is not None or args.end is not None):
        p.error('--retranscribe 不可与 --start/--end 同用')
    if not 2 <= args.mixed_target <= args.mixed_max <= 30:
        p.error('混合模式段长须满足 2 <= target <= max <= 30')
    if not 0 <= args.language_confidence <= 1 or args.silence_min <= 0 or args.silence_db >= 0:
        p.error('请检查语言置信度或静音参数')
    if args.tail_min < 0:
        p.error('--tail-min 不能为负数')
    if args.chunk is not None or args.pad is not None:
        print('提示：--chunk 和 --pad 已弃用，混合模式使用非重叠停顿分段，固定语言使用整段识别。')
    for app in ('ffmpeg', 'ffprobe', 'whisper-cli'):
        if shutil.which(app) is None:
            p.error(f'找不到 {app}，请确认已安装并位于 PATH')
    if not args.model.is_file():
        p.error(f'找不到 Whisper 模型: {args.model}')
    if args.vad_model and not args.vad_model.is_file():
        p.error(f'找不到 VAD 模型: {args.vad_model}')
    videos = args.videos or sorted(
        f for f in Path.cwd().iterdir()
        if f.is_file() and f.suffix.lower() in MEDIA_SUFFIXES
    )
    if not videos:
        p.error('当前目录没有支持的音频或视频文件')
    # 同名的不同格式媒体会共用 SRT，不能在一次批处理中混用。
    targets = {}
    for video in videos:
        key = video.resolve().with_suffix('.srt')
        if key in targets:
            p.error(f'媒体文件共用同一个字幕路径，请单独指定其中一个: {targets[key]} / {video}')
        targets[key] = video
    failed = []
    for video in videos:
        try:
            if not video.is_file():
                raise FileNotFoundError(video)
            process(video, args)
        except Exception as exc:
            print(f'❌ {video}: {exc}')
            failed.append(str(video))
    if failed:
        raise SystemExit(f'处理失败 {len(failed)} 个文件: {", ".join(failed)}')


if __name__ == '__main__':
    main()
