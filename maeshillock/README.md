<p align="center">
  <img src="assets/mark.png" width="110" alt="매실락">
</p>

<h1 align="center">매실락</h1>

<p align="center">
  <b>PC 사용 시간 기록 + 집중 모드</b><br>
  어디에 시간을 썼는지 보여 주고, 집중하는 동안 게임 같은 딴짓 프로그램을 자동으로 닫아 줍니다.
</p>

<p align="center">
  <img src="docs/focus.png" width="380" alt="집중 화면">
  <img src="docs/week.png" width="380" alt="이번 주 리포트">
</p>

## 기능

| | 무료 | Pro (9,900원, 한 번 결제) |
|---|---|---|
| 프로그램별 사용 시간 (오늘) | ✓ | ✓ |
| 집중 타이머 | ✓ | ✓ |
| 집중 중 게임 자동 종료 | 기본 게임 목록 | 원하는 프로그램 직접 고르기 |
| 사이트 막기 (유튜브, 넷플릭스 등) | | ✓ |
| 강제 모드 (끝날 때까지 못 멈춤) | | ✓ |
| 비밀번호 잠금 (자녀 PC 관리) | | ✓ |
| 이번 주 리포트 | | ✓ |

- 자리를 비운 시간(2분 이상 입력 없음)과 절전 시간은 사용 시간에서 빠집니다.
- 기록은 이 PC의 `%USERPROFILE%\.maeshillock` 에만 저장되고 어디로도 보내지 않습니다. 창 제목은 저장하지 않습니다.
- 강제 모드 중에는 앱을 꺼도 윈도우를 다시 켜면 남은 시간부터 이어집니다.

## 개발

```bash
pip install psutil pystray pillow cryptography
python maeshillock_gui.py          # 실행
python tests/test_core.py      # 테스트
```

Windows 에서 `build.bat` 을 실행하면 `dist\` 에 exe 와 설치 프로그램이 만들어집니다.
이 폴더가 바뀐 채로 GitHub 에 푸시하면 Actions(MaeshilLock 워크플로)가 테스트, 빌드, 설치 확인까지 하고 결과물을 Artifacts 로 올립니다.

## 판매 준비 (Pro 라이선스)

라이선스 키는 Ed25519 서명 방식입니다. 앱 안에는 공개 키만 들어 있고, 키를 만드는 비밀 키는 판매자 PC에만 있습니다.

1. **한 번만:** 서명 키 만들기
   ```bash
   python tools/make_license.py init
   ```
   비밀 키가 `%USERPROFILE%\.maeshillock_signing_key` 에 저장되고, 공개 키가 `maeshillock_core.py` 에 들어갑니다.
   **비밀 키는 꼭 따로 백업하세요.** 잃어버리면 이미 배포한 앱에서 통하는 키를 더 이상 만들 수 없습니다. 절대 커밋하지 마세요.
   바뀐 `maeshillock_core.py` 는 커밋하고 다시 빌드합니다.
2. **결제 페이지:** 토스페이먼츠 링크 결제, 페이앱, Gumroad 등에서 9,900원 상품을 만들고, 주소를 `maeshillock_gui.py` 의 `BUY_URL` 에 넣습니다.
3. **주문이 들어올 때마다:** 키를 만들어 구매자에게 보냅니다.
   ```bash
   python tools/make_license.py new 주문번호
   ```

## 알아 둘 점

- 오픈소스라서 코드를 고치면 Pro 확인을 우회할 수 있습니다. 대부분의 사용자는 그렇게 하지 않지만, 걱정되면 저장소를 비공개로 돌리세요.
- 관리자 권한으로 실행된 게임은 닫지 못할 수 있습니다.
- 작업 관리자로 강제 종료하는 것까지 막지는 못합니다. 다만 강제 모드는 다시 켜면 남은 시간부터 이어집니다.
- 코드 서명이 없으면 처음 실행할 때 "Windows의 PC 보호" 창이 뜹니다. **추가 정보 → 실행** 을 누르면 됩니다.
