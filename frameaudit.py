"""Offline video quality checks using FFmpeg and Python standard library."""
import argparse
import json
import math
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

VERSION = '0.1.0'
W, H = 64, 36
SIZE = W * H


def probe(path):
    output = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_streams', '-show_format', '-of', 'json', str(path)])
    data = json.loads(output)
    if not data.get('streams'):
        raise ValueError('No video stream found')
    return data['streams'][0], data.get('format', {})


def scan_frames(frames, black_level=24, black_fraction=.98, duplicate_threshold=1., cut_threshold=30.):
    """Frame indices are zero-based; cut index refers to the incoming frame."""
    previous = None
    black, duplicate, cuts = [], [], []
    count = 0
    for i, frame in enumerate(frames):
        if len(frame) != SIZE:
            raise ValueError('Incomplete decoded frame')
        if sum(x <= black_level for x in frame) / SIZE >= black_fraction:
            black.append(i)
        if previous is not None:
            mad = sum(abs(a-b) for a,b in zip(frame, previous)) / SIZE
            if mad <= duplicate_threshold:
                duplicate.append(i)
            if mad >= cut_threshold:
                cuts.append(i)
        previous = frame
        count += 1
    return {'frame_count': count, 'black_frames': black, 'near_duplicate_frames': duplicate, 'candidate_cuts': cuts}


def frame_stream(path):
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', str(path), '-map', '0:v:0', '-an', '-sn', '-dn', '-vf', f'scale={W}:{H},format=gray', '-vsync', '0', '-f', 'rawvideo', '-pix_fmt', 'gray', 'pipe:1']
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as p:
        try:
            while True:
                frame = p.stdout.read(SIZE)
                if not frame:
                    break
                yield frame
            if p.wait() != 0:
                raise RuntimeError('FFmpeg decoding failed')
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()


def compare_cuts(actual, expected, tolerance):
    """Match in order, one-to-one; tolerance expressed in frames."""
    i = j = 0
    missing, unexpected, matches = [], [], []
    actual, expected = sorted(actual), sorted(expected)
    while i < len(expected) and j < len(actual):
        e, a = expected[i], actual[j]
        if a < e-tolerance:
            unexpected.append(a); j += 1
        elif a > e+tolerance:
            missing.append(e); i += 1
        else:
            matches.append({'expected':e, 'actual':a, 'offset':a-e}); i += 1; j += 1
    return {'matches':matches, 'missing':missing+expected[i:], 'unexpected':unexpected+actual[j:]}


def audit(path, spec, args):
    stream, fmt = probe(path)
    fps = float(Fraction(stream.get('avg_frame_rate', '0/1'))) if stream.get('avg_frame_rate') not in (None, '0/0') else None
    duration = next((float(v) for v in [stream.get('duration'), fmt.get('duration')] if v not in (None,'N/A')), None)
    result = scan_frames(frame_stream(path), args.black_level, args.black_fraction, args.duplicate_threshold, args.cut_threshold)
    result.update({'file':str(path), 'width':stream['width'], 'height':stream['height'], 'average_fps':fps, 'duration_seconds':duration, 'analysis_resolution':[W,H]})
    issues = []
    if not result['frame_count']:
        issues.append('No decoded frames')
    for key in ['width','height','frame_count']:
        if key in spec and result[key] != spec[key]:
            issues.append(f'{key}: expected {spec[key]}, got {result[key]}')
    for key, tol in [('average_fps', .01), ('duration_seconds', .04)]:
        if key in spec and (result[key] is None or abs(result[key]-spec[key]) > tol):
            issues.append(f'{key}: expected {spec[key]}, got {result[key]}')
    for name, default in [('black_frames', 0), ('near_duplicate_frames', None)]:
        limit = spec.get('max_'+name, default)
        if limit is not None and len(result[name]) > limit:
            issues.append(f'{name}: {len(result[name])} exceeds {limit}')
    if 'expected_cut_count' in spec and len(result['candidate_cuts']) != spec['expected_cut_count']:
        issues.append('Candidate cut count differs from specification')
    if 'expected_cut_frames' in spec:
        comparison = compare_cuts(result['candidate_cuts'], spec['expected_cut_frames'], spec.get('cut_tolerance_frames', 1))
        result['cut_comparison'] = comparison
        if comparison['missing'] or comparison['unexpected']:
            issues.append('Candidate cut positions differ from specification')
    result['issues'] = issues
    result['passed'] = not issues
    result['thresholds'] = {k:getattr(args,k) for k in ['black_level','black_fraction','duplicate_threshold','cut_threshold']}
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('video', type=Path)
    p.add_argument('--spec', type=Path, help='JSON delivery specification')
    p.add_argument('--output', type=Path, help='Write JSON report')
    p.add_argument('--black-level', type=int, default=24)
    p.add_argument('--black-fraction', type=float, default=.98)
    p.add_argument('--duplicate-threshold', type=float, default=1.)
    p.add_argument('--cut-threshold', type=float, default=30.)
    p.add_argument('--version', action='version', version=VERSION)
    args = p.parse_args(argv)
    if not (0<=args.black_level<=255 and 0<args.black_fraction<=1 and 0<=args.duplicate_threshold<args.cut_threshold<=255):
        p.error('Invalid detection thresholds')
    try:
        if not all(shutil.which(s) for s in ['ffmpeg','ffprobe']):
            raise RuntimeError('FFmpeg and ffprobe must be on PATH')
        if not args.video.is_file():
            raise ValueError('Video must be a local file')
        spec = json.loads(args.spec.read_text(encoding='utf-8')) if args.spec else {}
        if not isinstance(spec, dict):
            raise ValueError('Specification must be a JSON object')
        allowed = {'width','height','frame_count','average_fps','duration_seconds','max_black_frames','max_near_duplicate_frames','expected_cut_count','expected_cut_frames','cut_tolerance_frames'}
        if spec.keys()-allowed:
            raise ValueError('Unknown spec fields: '+', '.join(sorted(spec.keys()-allowed)))
        for k,v in spec.items():
            if k == 'expected_cut_frames':
                if not isinstance(v,list) or any(type(x) is not int or x<1 for x in v) or len(set(v))!=len(v):
                    raise ValueError('expected_cut_frames must contain unique positive integers')
            elif k in ('average_fps','duration_seconds'):
                if type(v) not in (int,float) or not math.isfinite(v) or v<=0:
                    raise ValueError(f'{k} must be positive and finite')
            elif type(v) is not int or v<0 or (k in ('width','height','frame_count') and v==0):
                raise ValueError(f'{k} must be a valid nonnegative integer')
        if args.output and args.output.resolve() in {args.video.resolve(), args.spec.resolve() if args.spec else None}:
            raise ValueError('Output must not overwrite input video or specification')
        report = audit(args.video, spec, args)
        payload = json.dumps(report, ensure_ascii=False, indent=2)+'\n'
        if args.output:
            args.output.write_text(payload, encoding='utf-8')
        else:
            print(payload, end='')
        return 0 if report['passed'] else 1
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, ZeroDivisionError, subprocess.SubprocessError) as exc:
        print(f'frameaudit: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
