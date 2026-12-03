# 매가드 (MaeGuard)

Windows 실시간 다운로드 감시 보안 도구 (Python + tkinter, 트레이 상주). 무료 오픈소스.
브랜드는 **MSHL** (이름은 매실 + Guard), 저장소는 GitHub 조직 **MSHL-Program**의 `maeguard` (예전 주소 `MSHwild/megad`는 자동으로 넘어감).
같은 브랜드의 형제 앱: 매실락 (`MSHL-Program/maeshillock`, PC 사용 시간 + 집중 모드).

## 파일
- `maeguard.py`: 검사 엔진, 감시, 격리. `maeguard_engines.py`: Defender/YARA/MalwareBazaar/VirusTotal 연동(선택).
- `maeguard_gui.py`: 화면, 트레이, 자동 실행, 한 번만 실행(포트 47391).
- `installer.nsi` (UTF-8 BOM 필수), `build.bat`, `.github/workflows/build.yml`.
- 테스트: `python tests/test_maeguard.py`.

## 배포
- GitHub Release를 만들면 CI가 태그의 `x.y.z`로 버전을 맞춰 빌드하고 `MaeGuard_Setup_x.y.z.exe`를 붙인다. 태그는 숫자 세 개.
- 라이선스 MIT, 저작권자·게시자 **MSHL**.

## 코드 서명
SignPath Foundation 무료 서명 신청용 `CODE_SIGNING_POLICY.md`가 있다. 조건: 공개 저장소, OSI 라이선스, CI에서만 빌드, 2단계 인증, 서명마다 수동 승인. **저장소는 공개로 유지할 것.**

## 남은 일
- [ ] `mshl/jolly-cerf-uck5ap` 브랜치의 "MSHL 라이선스/게시자" 변경(LICENSE, installer.nsi의 CompanyName·LegalCopyright·Publisher)을 `main`에 머지. 그 브랜치에 있던 매실락 폴더는 이미 별도 저장소로 옮기고 지웠다.
