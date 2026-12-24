"""가이드 영상의 한국어 나레이션 대본과 음성 생성기.

    python3 demo/video/narration.py      # demo/video/voice/ 를 다시 만든다 (pip install supertonic, ffmpeg 필요)

음성은 공개 모델 Supertonic 3(OpenRAIL-M)으로 만든 AI 음성이다. 처음 실행할 때 모델(약 400MB)을 받는다.
만든 음성은 저장소에 두므로, 대본을 고칠 때만 다시 실행하면 된다. 고친 문장만 새로 만든다.
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
VOICE_DIR = os.path.join(HERE, "voice")
MANIFEST = os.path.join(VOICE_DIR, "clips.json")
VOICE = "F1"
SPEED = 1.08
STEPS = 10
MIN_GAP = 0.15  # 문장 사이에 두는 최소 간격(초)

# (장면, 장면 안에서 시작하는 시각, 읽을 문장). 영어와 숫자는 소리 나는 대로 적는다.
SCRIPT = (
    ("소개", 0.7, "레디스는 키와 값을 메모리에 저장하는 저장소입니다."),
    ("소개", 5.3, "가이드 여덟 단계를 따라, 작은 레디스를 아래부터 쌓습니다."),
    ("Step 1", 0.4, "양 끝에 빈 노드를 둔 리스트입니다."),
    ("Step 1", 3.2, "새 키는 항상 맨 앞에 넣습니다."),
    ("Step 1", 6.3, "다시 쓴 키는 맨 앞으로 옮깁니다."),
    ("Step 1", 9.1, "자리가 모자라면 맨 뒤의 키를 뺍니다."),
    ("Step 2", 0.5, "해시 맵은 키를 섞어 숫자 하나로 만듭니다."),
    ("Step 2", 4.4, "버킷 개수로 나눈 나머지가, 키의 자리입니다."),
    ("Step 2", 7.9, "키를 넣을수록 버킷이 가득 찹니다."),
    ("Step 2", 10.7, "일곱 번째 키가 기준을 넘으면,"),
    ("Step 2", 13.3, "버킷을 두 배로 늘리고, 모든 키의 자리를 다시 계산합니다."),
    ("Step 3", 0.3, "최소 힙은 새 값을 맨 끝에 넣고,"),
    ("Step 3", 2.9, "부모보다 작으면 위로 올립니다."),
    ("Step 3", 6.6, "팔 초는 두 번 올라가, 맨 위에 도착합니다."),
    ("Step 3", 10.6, "맨 위를 꺼내면, 다음으로 작은 값이 올라옵니다."),
    ("Step 4", 0.5, "이제 세 부품을 하나로 조립합니다."),
    ("Step 4", 4.2, "해시 맵은 값과 함께, 리스트 노드의 위치도 기억합니다."),
    ("Step 4", 8.9, "그래서 키를 찾자마자, 노드를 맨 앞으로 옮깁니다."),
    ("Step 5", 0.3, "메모리 한도를 삼십 바이트로 정하고,"),
    ("Step 5", 3.0, "키와 값의 크기를 더해 사용량을 셉니다."),
    ("Step 5", 6.7, "세 번째 키를 저장하면 한도를 넘습니다."),
    ("Step 5", 10.6, "그래서 가장 오래 안 쓴 키를 지웁니다."),
    ("Step 5", 14.0, "다시 한도 안으로 돌아왔습니다."),
    ("Step 6", 0.4, "만료 시각은 엔트리와 힙, 두 곳에 적습니다."),
    ("Step 6", 5.0, "값을 덮어쓰면 만료가 사라지고, 힙에는 낡은 기록만 남습니다."),
    ("Step 6", 10.4, "낡은 기록은 버리고, 키는 그대로 둡니다."),
    ("Step 6", 14.0, "만료 시각이 지난 키는 실제로 지웁니다."),
    ("둘러보기", 0.4, "완성한 저장소를 가까이에서 봅니다."),
    ("둘러보기", 3.1, "해시 맵은 값을 바로 찾고,"),
    ("둘러보기", 5.3, "리스트는 쓴 순서를 기억하고,"),
    ("둘러보기", 7.7, "힙은 먼저 만료될 키를 맨 앞에 둡니다."),
    ("둘러보기", 10.7, "세 구조가 일을 나눠 맡습니다."),
    ("Step 7", 0.7, "입력한 명령은 공백을 기준으로 나눕니다."),
    ("Step 7", 5.9, "나눈 토큰에서 어떤 명령인지 찾고,"),
    ("Step 7", 9.7, "저장소가 일을 마치면 결과를 출력합니다."),
    ("연결", 0.3, "지금까지 만든 부품은 다섯 개입니다."),
    ("연결", 3.3, "다섯 부품이 이어져, 하나의 프로그램이 됩니다."),
    ("Step 8", 0.4, "층마다 테스트로 확인합니다."),
    ("Step 8", 3.2, "시간은 가짜 시계로 넘겨, 기다리지 않습니다."),
    ("Step 8", 7.0, "모든 테스트를 통과했습니다."),
    ("결과", 0.4, "이제 가이드의 명령을 순서대로 입력합니다."),
    ("결과", 5.2, "세 번째 키를 저장하자, 첫 번째 키가 제거됩니다."),
    ("결과", 9.4, "제거된 키를 조회하면 값이 없습니다."),
    ("결과", 12.6, "두 번째 키에는 삼 초 만료를 겁니다."),
    ("결과", 17.5, "삼 초가 지나면, 그 키도 사라집니다."),
    ("결과", 21.1, "한도보다 큰 값과 없는 명령은 에러로 막습니다."),
    ("결과", 24.9, "모든 출력이 가이드와 같습니다."),
    ("요약", 0.4, "작은 레디스는 키로 값을 찾고,"),
    ("요약", 3.2, "오래된 키를 비우고,"),
    ("요약", 6.0, "때가 되면 만료시킵니다."),
    ("완성", 4.6, "직접 만든 작은 레디스가 완성됐습니다."),
)


def load_clips():
    with open(MANIFEST, encoding="utf-8") as fh:
        return json.load(fh)["clips"]


def save_clips(clips):
    with open(MANIFEST, "w", encoding="utf-8") as fh:
        json.dump({"model": "supertonic-3", "clips": clips}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def timeline(starts):
    """장면별 시작 시각을 받아 [(절대 시각, 음성 정보), ...]를 돌려준다. 말이 겹치면 오류를 낸다."""
    clips = load_clips()
    if [clip["text"] for clip in clips] != [text for _, _, text in SCRIPT]:
        raise ValueError("대본과 음성이 다릅니다. python3 demo/video/narration.py 를 다시 실행하세요.")
    placed = [(starts[scene] + at, clip) for (scene, at, _), clip in zip(SCRIPT, clips)]
    for (start, clip), (following, _) in zip(placed, placed[1:]):
        if start + clip["seconds"] + MIN_GAP > following:
            raise ValueError("나레이션이 겹칩니다({:.2f}초 부족): {}".format(
                start + clip["seconds"] + MIN_GAP - following, clip["text"]))
    return placed


def trim(wav, rate):
    """앞뒤의 조용한 부분을 잘라 시작 시각이 정확히 맞게 한다."""
    import numpy as np
    loud = np.flatnonzero(np.abs(wav) > 0.01 * np.abs(wav).max())
    return wav[max(0, loud[0] - rate // 50):loud[-1] + rate // 12]


def synthesize(tts, style, text, path):
    import numpy as np
    import soundfile
    wav, _ = tts.synthesize(text, voice_style=style, lang="ko", total_steps=STEPS, speed=SPEED)
    wav = trim(np.squeeze(wav), tts.sample_rate)
    with tempfile.TemporaryDirectory() as folder:
        source = os.path.join(folder, "clip.wav")
        soundfile.write(source, wav, tts.sample_rate)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", source, "-ac", "1", "-c:a", "libopus",
                        "-b:a", "48k", path], check=True)
    return round(len(wav) / tts.sample_rate, 3)


def main():
    from supertonic import TTS
    tts = TTS(model_dir=os.environ.get("SUPERTONIC_MODEL_DIR"))
    style = tts.get_voice_style(VOICE)
    os.makedirs(VOICE_DIR, exist_ok=True)
    made = load_clips() if os.path.exists(MANIFEST) else []
    clips = []
    for number, (_, _, text) in enumerate(SCRIPT, 1):
        clip = {"file": "{:02d}.ogg".format(number), "text": text, "voice": VOICE, "speed": SPEED}
        same = next((old for old in made if {**old, "seconds": 0} == {**clip, "seconds": 0}), None)
        clips.append(same or {**clip, "seconds": synthesize(tts, style, text, os.path.join(VOICE_DIR, clip["file"]))})
        save_clips(clips + made[len(clips):])  # 중간에 멈춰도 이어서 만들 수 있다
    save_clips(clips)
    print("{}: {}개, {:.1f}초".format(VOICE_DIR, len(clips), sum(clip["seconds"] for clip in clips)))


if __name__ == "__main__":
    sys.exit(main())
