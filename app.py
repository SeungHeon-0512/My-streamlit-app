"""
음악 빠르기·박자·분위기 기반 편집점 도우미 — Streamlit UI
실행: streamlit run app.py
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import librosa
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from analyzer import AnalysisResult, analyze_audio, result_to_dict

st.set_page_config(page_title="뮤직 컷 어시스턴트", layout="wide")


@st.cache_data(show_spinner=False)
def _load_from_bytes(data: bytes, sr: int, suffix: str) -> tuple[np.ndarray, int]:
    suf = suffix if suffix.startswith(".") else f".{suffix}"
    with tempfile.NamedTemporaryFile(suffix=suf, delete=False) as f:
        f.write(data)
        path = f.name
    try:
        y, s = librosa.load(path, sr=sr, mono=True)
        return y, s
    finally:
        Path(path).unlink(missing_ok=True)


def plot_timeline(res: AnalysisResult, y: np.ndarray, sr: int, max_points: int = 8000) -> plt.Figure:
    n = len(y)
    if n > max_points:
        idx = np.linspace(0, n - 1, max_points, dtype=int)
        yy = y[idx]
        t = idx.astype(float) / sr
    else:
        yy = y
        t = np.arange(n) / sr
    fig, ax = plt.subplots(figsize=(12, 3), dpi=100)
    ax.plot(t, yy, color="#2d6a4f", linewidth=0.4, alpha=0.85)
    for bt in res.beat_times:
        ax.axvline(bt, color="#1b4332", alpha=0.35, linewidth=0.8)
    for ct in res.suggested_cuts:
        ax.axvline(ct, color="#d62828", alpha=0.5, linewidth=1.0, linestyle="--")
    ax.set_xlim(0, res.duration_sec)
    ax.set_xlabel("시간 (초)")
    ax.set_ylabel("파형")
    ax.set_title("녹색 세로선: 박자 · 빨간 점선: 제안 컷(박+온셋 병합)")
    fig.tight_layout()
    return fig


def main() -> None:
    st.title("뮤직 컷 어시스턴트")
    st.caption("음악 BPM·박 시점·온셋·에너지 구간을 분석해 영상 편집점 후보를 제안합니다.")

    col_a, col_b = st.columns(2)
    with col_a:
        sr = st.selectbox("샘플 레이트 (분석 속도/정밀도)", [22050, 44100], index=0)
    with col_b:
        merge_ms = st.slider("컷 최소 간격 (ms)", 20, 200, 40, 10)

    include_onsets = st.checkbox("강한 리듬 변화(온셋)도 컷 후보에 포함", value=True)

    uploaded = st.file_uploader("오디오 파일 (wav, mp3, flac 등)", type=None)

    if not uploaded:
        st.info("파일을 올리면 분석을 시작합니다. MP3는 [ffmpeg](https://ffmpeg.org/)가 설치되어 있으면 더 안정적입니다.")
        return

    raw = uploaded.getvalue()
    ext = Path(uploaded.name).suffix.lower() or ".wav"
    with st.spinner("오디오 로드 및 분석 중…"):
        y, s = _load_from_bytes(raw, int(sr), ext)
        res = analyze_audio(
            y,
            s,
            onset_merge_sec=merge_ms / 1000.0,
            include_onsets_in_cuts=include_onsets,
        )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("길이", f"{res.duration_sec:.1f} s")
    m2.metric("추정 BPM", f"{res.bpm:.1f}")
    m3.metric("박자 수", len(res.beat_times))
    m4.metric("제안 컷 수", len(res.suggested_cuts))

    st.subheader("타임라인")
    fig = plot_timeline(res, y, s)
    st.pyplot(fig)
    plt.close(fig)

    if res.mood_segments:
        st.subheader("구간별 분위기 (에너지 기준)")
        df_m = pd.DataFrame(
            [
                {
                    "시작(s)": round(s.start, 2),
                    "끝(s)": round(s.end, 2),
                    "에너지(상대)": round(s.energy_norm, 2),
                    "밝기(상대)": round(s.brightness_norm, 2),
                    "라벨": s.label_ko,
                }
                for s in res.mood_segments
            ]
        )
        st.dataframe(df_m, use_container_width=True, hide_index=True)

    st.subheader("보내기 (편집 프로그램에 타임코드로 활용)")
    d = result_to_dict(res)
    json_str = json.dumps(d, ensure_ascii=False, indent=2)
    cuts_df = pd.DataFrame(
        {
            "time_sec": res.suggested_cuts,
            "timecode_mmss": [
                f"{int(t // 60):02d}:{t % 60:06.3f}" for t in res.suggested_cuts
            ],
        }
    )
    csv_cuts = cuts_df.to_csv(index=False).encode("utf-8-sig")

    c1, c2, c3 = st.columns(3)
    with c1:
        st.download_button("컷 시점 CSV", csv_cuts, "edit_cuts.csv", "text/csv")
    with c2:
        st.download_button("전체 분석 JSON", json_str.encode("utf-8-sig"), "analysis.json", "application/json")
    with c3:
        beats_df = pd.DataFrame({"beat_time_sec": res.beat_times})
        st.download_button(
            "박자만 CSV",
            beats_df.to_csv(index=False).encode("utf-8-sig"),
            "beats_only.csv",
            "text/csv",
        )

    with st.expander("Premiere / DaVinci 등에서 쓰는 팁"):
        st.markdown(
            """
            - **CSV의 `time_sec`** 열을 스프레드시트로 열어 마커 시간으로 복사하거나,  
              스크립트로 마커를 찍는 방식으로 연동할 수 있습니다.
            - **박자만 CSV**는 순수 비트에 맞춘 컷만 필요할 때 사용하세요.
            - BPM이 반박자로 잡히면 편집기에서 속도 2배/0.5배로 맞추거나,  
              `hop_length`를 바꾸려면 `analyzer.py`의 `analyze_audio` 인자를 조정하세요.
            """
        )


if __name__ == "__main__":
    main()
