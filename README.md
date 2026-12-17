# Riftbound 대회 알림

[playriftbound.com 이벤트](https://playriftbound.com/ko-KR/events)를 30분마다 확인해서
**새로 올라온 대회**와 **자리가 난 대회**를 카카오톡(나에게 보내기)이나 Discord로 알려줍니다.
신청은 알림의 링크를 눌러 직접 합니다.

## 설정

### 1. 카카오 토큰 발급 (내 PC에서 1회)
1. [Kakao Developers](https://developers.kakao.com) → 내 애플리케이션 → 애플리케이션 추가
2. 앱 키에서 **REST API 키** 복사
3. 카카오 로그인 활성화, Redirect URI에 `http://localhost` 등록
4. 동의항목에서 **카카오톡 메시지 전송(talk_message)** 켜기
5. 플랫폼 → Web에 `https://playriftbound.com` 등록 (메시지 버튼 링크용)
6. 실행:
   ```bash
   python3 riftbound_monitor.py --kakao-login <REST_API_KEY> http://localhost
   ```
   마지막에 출력되는 `KAKAO_REST_KEY`, `KAKAO_REFRESH_TOKEN` 값을 메모합니다.

### 2. 저장소 Secrets 등록
Settings → Secrets and variables → Actions → **New repository secret**

| 이름 | 값 |
|---|---|
| `KAKAO_REST_KEY` | REST API 키 |
| `KAKAO_REFRESH_TOKEN` | 위에서 출력된 refresh token |
| `GH_PAT` | 이 저장소에 **Secrets: Read and write** 권한만 준 fine-grained 토큰 (카카오 토큰 자동 갱신용) |
| `KAKAO_CLIENT_SECRET` | (선택) 카카오 앱에서 Client Secret을 켠 경우 |
| `DISCORD_WEBHOOK` | (선택) Discord로도 받으려면 |

### 3. 검색 조건 (선택)
Settings → Secrets and variables → Actions → **Variables** 탭에 `MONITOR_ARGS` 추가. 기본값은 `--km 30`(서울시청 기준 30km).

예: `--km 20 --type NEXUS_NIGHT --keyword 홍대`  
다른 기준 위치: `--lat 37.5563 --lng 126.9220 --km 10`

### 4. 시작
Actions 탭 → Riftbound monitor → **Run workflow**. 첫 실행은 현재 목록만 저장하고, 그 다음 실행부터 알림이 옵니다.

## 참고
- 비공개 저장소라 무료 실행 시간(월 2,000분) 안에 들도록 30분마다 확인합니다. 저장소를 공개로 바꾸면 `.github/workflows/monitor.yml`의 cron을 `*/5 * * * *`로 줄여도 무료입니다.
- GitHub의 예약 실행은 몇 분씩 늦어지기도 합니다.
- 사이트가 바뀌어 조회가 실패하면 워크플로가 실패로 표시되고 GitHub가 메일로 알려줍니다.
