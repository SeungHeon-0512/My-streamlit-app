# 뮤직 컷 어시스턴트

음악 BPM·박자·온셋·분위기를 분석해 영상 편집점 후보를 제안하는 [Streamlit](https://streamlit.io) 앱입니다.

## 로컬 실행

```bash
pip install -r requirements.txt
streamlit run app.py
```

Windows에서는 `run.bat`을 실행해도 됩니다.

## 웹(사이트)에 올리기

이 폴더(`music-beat-editor`)를 **GitHub 저장소 루트**로 두는 것이 가장 단순합니다. (상위 `c:\001` 전체가 아니라 이 폴더만 푸시해도 됩니다.)

### 1) Streamlit Community Cloud (무료, 추천)

1. [GitHub](https://github.com)에 새 저장소를 만들고 이 폴더 내용을 푸시합니다.
2. [share.streamlit.io](https://share.streamlit.io)에 로그인 후 **New app**을 누릅니다.
3. 저장소·브랜치를 고르고 **Main file path**에 `app.py`를 지정합니다.
4. **Advanced settings**에서 Python 3.11을 권장합니다. `packages.txt`로 서버에 `ffmpeg`가 설치되어 MP3 등 디코딩이 안정적입니다.
5. Deploy 후 발급되는 `*.streamlit.app` 주소로 브라우저에서 접속합니다.

### 2) Hugging Face Spaces (무료)

1. [huggingface.co/spaces](https://huggingface.co/spaces)에서 **Create new Space** → SDK **Streamlit** 선택.
2. 저장소에 이 프로젝트 파일을 업로드하거나 Git으로 푸시합니다.
3. Space 설정에 **ffmpeg**가 필요하면 Space의 **Settings → Dev mode / Docker** 등 문서를 참고해 빌드에 `ffmpeg`를 넣거나, 가능하면 **Docker** Space로 전환 후 아래 Dockerfile을 사용합니다.

Space용 `README.md` 맨 위에 넣을 수 있는 메타데이터 예시는 다음과 같습니다.

```yaml
---
title: 뮤직 컷 어시스턴트
emoji: 🎬
sdk: streamlit
app_file: app.py
---
```

### 3) Render / Railway / 기타 (Docker)

저장소 루트의 `Dockerfile`로 배포합니다.

- **Render**: New → Web Service → GitHub 연결 → **Docker** 빌드 선택. `render.yaml`을 쓰려면 Blueprint로 연결합니다.
- **Railway / Fly.io** 등: Docker 이미지 빌드 후 `PORT` 환경 변수를 주입하면 `CMD`에서 해당 포트로 Streamlit이 뜹니다.

로컬에서 Docker만 테스트할 때:

```bash
docker build -t music-beat-editor .
docker run -p 8501:8501 -e PORT=8501 music-beat-editor
```

브라우저에서 `http://localhost:8501` 로 접속합니다.

## 파일 안내

| 파일 | 역할 |
|------|------|
| `app.py` | 웹 UI |
| `analyzer.py` | 오디오 분석 |
| `requirements.txt` | Python 패키지 |
| `packages.txt` | Streamlit Cloud용 시스템 패키지(ffmpeg 등) |
| `Dockerfile` | 컨테이너 배포 |
| `.streamlit/config.toml` | 업로드 용량·서버 바인딩 등 |

업로드한 음원은 서버 메모리에서만 처리되며, 기본 설정으로 영구 저장하지 않습니다.
