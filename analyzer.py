"""
음원에서 템포(BPM), 박 시점, 온셋, 구간별 에너지(분위기 힌트)를 추출합니다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import librosa
import numpy as np


@dataclass
class MoodSegment:
    start: float
    end: float
    energy_norm: float  # 0~1 트랙 내 상대
    brightness_norm: float  # 스펙트럼 중심 상대
    label_ko: str


@dataclass
class AnalysisResult:
    duration_sec: float
    bpm: float
    beat_times: np.ndarray
    onset_times: np.ndarray
    suggested_cuts: np.ndarray
    mood_segments: list[MoodSegment]
    sample_rate: int
    meta: dict[str, Any] = field(default_factory=dict)


def _merge_nearby(times: np.ndarray, min_gap_sec: float) -> np.ndarray:
    if times.size == 0:
        return times
    t = np.sort(np.unique(np.asarray(times, dtype=float)))
    out = [float(t[0])]
    for x in t[1:]:
        if x - out[-1] >= min_gap_sec:
            out.append(float(x))
    return np.array(out, dtype=float)


def analyze_audio(
    y: np.ndarray,
    sr: int,
    *,
    hop_length: int = 512,
    onset_merge_sec: float = 0.04,
    include_onsets_in_cuts: bool = True,
    onset_backtrack: bool = True,
) -> AnalysisResult:
    y = np.asarray(y, dtype=np.float32)
    if y.ndim > 1:
        y = np.mean(y, axis=1)
    duration = float(librosa.get_duration(y=y, sr=sr))

    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, hop_length=hop_length)
    bpm = float(np.asarray(tempo).reshape(-1)[0]) if np.size(tempo) else 120.0
    beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=hop_length)

    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop_length)
    onset_frames = librosa.onset.onset_detect(
        onset_envelope=onset_env,
        sr=sr,
        hop_length=hop_length,
        backtrack=onset_backtrack,
        units="frames",
    )
    onset_times = librosa.frames_to_time(onset_frames, sr=sr, hop_length=hop_length)

    if include_onsets_in_cuts:
        pool = np.concatenate([beat_times, onset_times])
    else:
        pool = beat_times.astype(float)
    suggested = _merge_nearby(pool, onset_merge_sec)

    # 구간별 RMS 에너지 + 스펙트럼 중심 (분위기 프록시)
    win_sec = 2.0
    hop_sec = 1.0
    win_samples = max(1, int(win_sec * sr))
    hop_samples = max(1, int(hop_sec * sr))
    segments: list[MoodSegment] = []
    if duration > 0.1:
        rms_list: list[float] = []
        cent_list: list[float] = []
        starts: list[float] = []
        for start in np.arange(0.0, max(duration - 0.05, 0.0), hop_sec):
            a = int(start * sr)
            b = min(a + win_samples, len(y))
            if b - a < win_samples // 4:
                break
            chunk = y[a:b]
            rms_list.append(float(np.sqrt(np.mean(chunk**2)) + 1e-12))
            cent = librosa.feature.spectral_centroid(y=chunk, sr=sr)
            cent_list.append(float(np.mean(cent)))
            starts.append(float(start))

        if rms_list:
            rms_arr = np.array(rms_list)
            cent_arr = np.array(cent_list)
            rms_spread = float(rms_arr.max() - rms_arr.min()) + 1e-12
            cent_spread = float(cent_arr.max() - cent_arr.min()) + 1e-12
            rms_n = (rms_arr - rms_arr.min()) / rms_spread
            cent_n = (cent_arr - cent_arr.min()) / cent_spread

            for i, st in enumerate(starts):
                en = float(rms_n[i])
                br = float(cent_n[i])
                if en < 0.35:
                    label = "차분·여유"
                elif en < 0.65:
                    label = "중간·밸런스"
                else:
                    label = "강렬·다이내믹"
                end = min(st + win_sec, duration)
                segments.append(
                    MoodSegment(
                        start=st,
                        end=end,
                        energy_norm=en,
                        brightness_norm=br,
                        label_ko=label,
                    )
                )

    meta = {
        "hop_length": hop_length,
        "onset_merge_sec": onset_merge_sec,
        "include_onsets": include_onsets_in_cuts,
    }
    return AnalysisResult(
        duration_sec=duration,
        bpm=bpm,
        beat_times=np.asarray(beat_times, dtype=float),
        onset_times=np.asarray(onset_times, dtype=float),
        suggested_cuts=suggested,
        mood_segments=segments,
        sample_rate=sr,
        meta=meta,
    )


def load_audio(path: str, target_sr: int = 22050) -> tuple[np.ndarray, int]:
    y, sr = librosa.load(path, sr=target_sr, mono=True)
    return y, sr


def result_to_dict(res: AnalysisResult) -> dict[str, Any]:
    return {
        "duration_sec": res.duration_sec,
        "bpm": res.bpm,
        "beat_times": res.beat_times.tolist(),
        "onset_times": res.onset_times.tolist(),
        "suggested_cuts": res.suggested_cuts.tolist(),
        "mood_segments": [
            {
                "start": s.start,
                "end": s.end,
                "energy_norm": s.energy_norm,
                "brightness_norm": s.brightness_norm,
                "label_ko": s.label_ko,
            }
            for s in res.mood_segments
        ],
        "sample_rate": res.sample_rate,
        "meta": res.meta,
    }
