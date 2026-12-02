<p align="center">
  <img src="assets/mark.png" width="140" alt="MaeGuard">
</p>

<h1 align="center">매가드 (MaeGuard)</h1>

<p align="center">
  <b>실시간 다운로드 감시 보안 도구</b><br>
  수상한 파일을 찾아내고, 왜 위험한지 설명한 뒤 차단할지 물어봅니다.
</p>

<p align="center">
  <img src="docs/screenshot.png" width="720" alt="스크린샷">
</p>

이름은 **매실(Maesil) + Guard** 에서 왔습니다.

## 매가드가 하는 일

매가드는 파일을 열어보기 전에 "이 파일이 무엇인 척을 하고 있는지"를 봅니다.
검사 로직은 매가드가 직접 구현했고, 모든 판단 근거를 한국어로 보여줍니다.

| 잡아내는 것 | 예시 |
|---|---|
| **위장 파일** | `사진.jpg.exe`, `보고서.pdf.scr`, 글자 뒤집기(RTLO)로 확장자를 숨긴 파일, 이미지인 척하는 실행파일 |
| **게이머 계정 탈취** | 디스코드 토큰 · 웹훅 전송, 로블록스 쿠키, 스팀 로그인 파일, 브라우저 저장 비밀번호를 노리는 코드 |
| **미끼 파일** | `free_robux_generator.exe`, 크랙 · 치트 · 키젠 이름의 실행파일 |
| **위험한 스크립트** | 인코딩된 PowerShell, 디펜더 끄기, 백업 삭제(랜섬웨어), 몰래 다운로드, 채굴 프로그램 |
| **문서 속 공격** | 열면 자동 실행되는 오피스 매크로, PDF 자바스크립트, 명령어를 실행하는 바로가기, HTML 밀반입 |
| **압축 속에 숨긴 것** | zip 안의 zip 안까지 3단계, 암호 걸린 압축 속 실행파일 |

그리고 이렇게 동작합니다.

- 다운로드가 **끝난 뒤에** 검사합니다. 받는 중인 임시 파일은 건드리지 않습니다.
- 바로 지우지 않고 **이유를 보여주고 물어봅니다.** 차단한 파일은 격리소에 실행 불가 상태로 보관되고, 언제든 복원할 수 있습니다.
- 창을 닫아도 트레이에서 계속 지키고, 컴퓨터를 켜면 자동으로 시작합니다.

## 함께 쓰는 엔진 (선택)

다른 보안 제품들이 그러듯, 매가드도 검증된 공개 엔진을 함께 써서 판단을 보강합니다.
매가드 자체 검사에 **추가로** 붙는 것이며, 없어도 매가드는 동작합니다.

| 엔진 | 역할 | 필요한 것 |
|---|---|---|
| Windows Defender | 마이크로소프트 엔진으로 한 번 더 확인 | 없음 |
| YARA ([YARA Forge](https://github.com/YARAHQ/yara-forge)) | 보안 업계 공개 규칙 약 5천 개, 주 1회 자동 갱신 | 없음 |
| MalwareBazaar | 최근 48시간 악성코드 해시 목록 | [abuse.ch](https://auth.abuse.ch) 무료 키 |
| VirusTotal | 70여 개 백신의 판정 조회 (파일이 아닌 해시만 전송) | [VirusTotal](https://www.virustotal.com) 무료 키 |

키는 프로그램의 **설정** 에서 입력합니다. 어디로 무엇을 보내는지는 [PRIVACY.md](PRIVACY.md) 에 정리되어 있습니다.

> 처음 보는 신종이나 실행된 뒤에야 드러나는 공격까지 모두 막는 보안 프로그램은 없습니다. Windows Defender를 켜 둔 상태에서 함께 쓰세요.

## 설치

[Releases](../../releases) 에서 `MaeGuard_Setup_x.y.z.exe` 를 받아 실행하세요.
관리자 권한 없이 설치되고, 설치 후에는 시계 옆 트레이에서 동작합니다.

아직 코드 서명이 없어서 처음 실행할 때 "Windows의 PC 보호" 창이 뜰 수 있습니다. **추가 정보 → 실행** 을 누르면 됩니다.

## 직접 빌드

Windows + Python 3.12 에서 `build.bat` 실행 → `dist/` 에 `MaeGuard.exe` 와 설치 파일이 생성됩니다.
GitHub 에서 릴리스를 Publish 하면 Actions 가 자동으로 빌드 · 테스트해서 설치 파일을 릴리스에 올립니다.
릴리스 태그에 들어간 숫자(`MaeGuard-B1.5.0` → 1.5.0)가 프로그램 버전이 됩니다.

```
python tests/test_maeguard.py
```

테스트는 실제 악성코드 없이 EICAR 표준 테스트 문자열과 직접 만든 무해한 샘플만 사용합니다.

## 구조

```
maeguard.py           검사 로직, 폴더 감시, 격리, CLI
maeguard_engines.py   Defender / VirusTotal / YARA 연동
maeguard_gui.py       GUI, 트레이, 자동 실행
installer.nsi         설치 파일 (NSIS)
tests/                자동 테스트
```

## 이용 조건 관련

VirusTotal 무료 API와 abuse.ch 데이터는 비상업적 용도로만 쓸 수 있습니다.
YARA 규칙은 저장소에 포함하지 않고 사용자 PC가 직접 내려받으며, 각 규칙의 라이선스는 규칙 파일 안에 표시되어 있습니다.

## 코드 서명

[SignPath Foundation](https://signpath.org/) 오픈소스 무료 코드 서명을 신청 중입니다. 서명 정책은 [CODE_SIGNING_POLICY.md](CODE_SIGNING_POLICY.md) 를 참고하세요.

## 라이선스

[MIT](LICENSE) · 개발: [MSHL-Program](https://github.com/MSHL-Program)
