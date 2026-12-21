# Riftbound 대회 알림

[playriftbound.com 이벤트](https://playriftbound.com/ko-KR/events)를 5분마다 확인해서
**새로 등록된 대회**를 카카오톡(나에게 보내기)이나 Discord로 알려줍니다.
신청은 알림의 링크를 눌러 직접 합니다.

## 설정

### 1. 카카오 앱 만들기
1. [Kakao Developers](https://developers.kakao.com) → 내 애플리케이션 → 애플리케이션 추가
2. 앱 키에서 **REST API 키** 복사
3. 카카오 로그인 활성화, Redirect URI에 `http://localhost` 등록
4. 동의항목에서 **카카오톡 메시지 전송(talk_message)** 켜기
5. 플랫폼 → Web에 `https://playriftbound.com` 등록 (메시지 버튼 링크용)

### 2. 저장소 Secrets 등록
Settings → Secrets and variables → Actions → **New repository secret**

| 이름 | 값 |
|---|---|
| `KAKAO_REST_KEY` | REST API 키 |
| `GH_PAT` | 이 저장소에 **Secrets: Read and write** 권한만 준 fine-grained 토큰 |
| `KAKAO_CLIENT_SECRET` | (선택) 카카오 앱에서 Client Secret을 켠 경우 |
| `DISCORD_WEBHOOK` | (선택) Discord로도 받으려면 |

### 2-1. 카카오 토큰 발급 (브라우저만으로)
1. 아래 주소의 `REST_API_KEY`를 내 키로 바꿔 브라우저에서 열고 동의합니다.
   `https://kauth.kakao.com/oauth/authorize?client_id=REST_API_KEY&redirect_uri=http://localhost&response_type=code&scope=talk_message`
2. "사이트에 연결할 수 없음" 페이지로 이동하면 정상입니다. 주소창의 `code=` 뒤 값을 복사합니다.
3. 바로(몇 분 안에) Actions → **Kakao setup** → **Run workflow**에 code를 붙여넣고 실행합니다.
4. 카카오톡 "나와의 채팅"에 연결 메시지가 오면 끝입니다. `KAKAO_REFRESH_TOKEN` Secret은 자동으로 저장됩니다.

(PC에 파이썬이 있으면 `python3 riftbound_monitor.py --kakao-login <REST_API_KEY> http://localhost`로도 발급할 수 있습니다.)

### 2-2. 다른 사람도 카카오톡으로 받기 (최대 10명)
알림은 각자의 카카오톡 "나와의 채팅"으로 갑니다. 자리 1번은 본인, 초대하는 사람은 2번부터 씁니다.
1. 초대할 사람에게 위 2-1의 동의 주소(`REST_API_KEY`를 내 키로 바꾼 것)를 보냅니다.
2. 그 사람이 동의한 뒤 이동된 `http://localhost/?code=...` 주소를 바로 보내달라고 합니다 (몇 분 안에 만료).
3. Actions → **Kakao setup** → **Run workflow**에서 **자리 번호**(2, 3, ...)를 고르고 code를 붙여넣어 실행합니다.
4. 그 사람 카카오톡에 연결 메시지가 오면 끝입니다. 다음 감시 실행부터 알림을 받습니다.

누가 몇 번인지는 따로 적어 두세요. 빼려면 Settings → Secrets에서 그 번호의 `KAKAO_REFRESH_TOKEN_번호`를 지웁니다.
같은 번호로 다시 등록하면 그 자리의 사람이 바뀝니다.

### 3. 검색 조건 (선택)
Settings → Secrets and variables → Actions → **Variables** 탭에 `MONITOR_ARGS` 추가. 기본값은 `--km 100 --pages 10`(서울시청 기준 100km). 범위를 크게 바꿀 때는 워크플로의 cache key(`state-v2-`)도 바꿔야 기존 대회가 한꺼번에 "새 대회"로 알림 오지 않습니다.

예: `--km 20 --type NEXUS_NIGHT --keyword 홍대`  
다른 기준 위치: `--lat 37.5563 --lng 126.9220 --km 10`

### 4. 시작
Actions 탭 → Riftbound monitor → **Run workflow**. 첫 실행은 현재 목록만 저장하고, 그 다음 실행부터 알림이 옵니다.

## 참고
- 공개 저장소에서만 무료입니다. 비공개로 바꾸면 하루 종일 도는 실행이 월 2,000분 무료 한도를 넘습니다.
- GitHub 예약 실행은 몇 시간씩 밀리기도 해서, 한 번 실행되면 약 5시간 40분 동안 5분마다 확인하고 끝나면 다음 실행이 이어받습니다.
- 알림 전송에 실패한 대회는 다음 확인 때 다시 보냅니다.
- 공개 저장소여도 Secrets 값은 외부에 보이지 않습니다. 토큰을 코드나 이슈에 붙여넣지만 마세요.
- 사이트가 바뀌어 조회가 실패하면 워크플로가 실패로 표시되고 GitHub가 메일로 알려줍니다.
