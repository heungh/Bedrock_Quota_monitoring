# Bedrock Claude 3 Haiku Token Limit Monitor

Amazon Bedrock Claude 3 Haiku 모델의 토큰 리밋을 모니터링하고 변경 시 알람을 발송하는 시스템입니다.

## 📊 Claude 3 Haiku Token Limits

현재 확인된 Claude 3 Haiku 토큰 리밋:

| 유형 | Quota Code | 현재 값 | 설명 |
|------|------------|---------|------|
| **On-demand** | L-8CE99163 | **6,000** tokens/minute | 일반 온디맨드 추론 |
| **Cross-region** | L-DCADBC78 | **12,000** tokens/minute | 교차 리전 추론 |
| Requests | L-2DC80978 | 8 requests/minute | 요청 수 제한 |


## 🚀 빠른 시작

### 1. 현재 토큰 리밋 확인

```bash
cd /Users/dolkal/Documents/Bedrock_monitoring
python3 test_token_limit.py
```

### 2. 모니터링 시스템 설정

```bash
# 이메일 알림과 함께 설정
python3 bedrock_token_monitor.py --email your-email@example.com --setup-only

# 모니터링 시작 (임계값 100, 5분 간격)
python3 bedrock_token_monitor.py --email your-email@example.com --threshold 100 --interval 300
```

### 3. 테스트용 짧은 간격 모니터링

```bash
# 5초 간격으로 테스트
python3 bedrock_token_monitor.py --email your-email@example.com --threshold 100 --interval 5
```

## 📈 예상 출력

```
=== Claude 3 Haiku Quota 검색 중 ===
✅ On-demand model inference tokens per minute for Anthropic Claude 3 Haiku: 6000 tokens/minute (Code: L-8CE99163)
✅ Cross-region model inference tokens per minute for Anthropic Claude 3 Haiku: 12000 tokens/minute (Code: L-DCADBC78)
🎯 선택된 quota: On-demand model inference tokens per minute for Anthropic Claude 3 Haiku = 6000 tokens/minute

토큰 리밋 모니터링 시작 (간격: 300초, 임계값: 100)
[2025-08-07 15:30:00] 현재 토큰 리밋: 6000
CloudWatch 메트릭 전송 완료: 6000 tokens
```

## 🔧 주요 기능

### 1. 정확한 Quota 감지
- Claude 3 Haiku On-demand (6,000 tokens/minute) 우선 선택
- Cross-region (12,000 tokens/minute) 대안 지원
- 동적 검색으로 fallback 처리

### 2. CloudWatch 통합
- 커스텀 메트릭: `Bedrock/TokenLimits`
- Dimensions: ModelName, Region, QuotaCode
- 자동 알람 생성 (임계값 이하 시)

### 3. SNS 알림
- 토큰 리밋 변경 감지 시 즉시 알림
- 임계값 이하 감소 시 경고 알림
- 상세한 변경 정보 포함

## 📊 모니터링 시나리오

### 시나리오 1: 정상 상태
```
[2025-08-07 15:30:00] 현재 토큰 리밋: 6000
[2025-08-07 15:35:00] 현재 토큰 리밋: 6000
```

### 시나리오 2: 리밋 감소 감지
```
[2025-08-07 15:30:00] 현재 토큰 리밋: 6000
[2025-08-07 15:35:00] 현재 토큰 리밋: 3000
🚨 토큰 리밋 변경 감지: 6000 -> 3000
알람 발송 완료
```

### 시나리오 3: 임계값 이하 감지
```
[2025-08-07 15:30:00] 현재 토큰 리밋: 150
[2025-08-07 15:35:00] 현재 토큰 리밋: 50
⚠️  토큰 리밋이 임계값(100) 이하입니다: 50
알람 발송 완료
```

## 🛠️ 설정 옵션

| 옵션 | 기본값 | 설명 |
|------|--------|------|
| `--region` | us-east-1 | AWS 리전 |
| `--email` | 없음 | 알림 받을 이메일 주소 |
| `--threshold` | 100 | 알람 임계값 (tokens/minute) |
| `--interval` | 300 | 모니터링 간격 (초) |
| `--setup-only` | False | 설정만 수행하고 종료 |

## 📧 알림 메시지 예시

```
제목: Bedrock 토큰 리밋 알림 - Claude 3 Haiku

Bedrock 토큰 리밋 변경 알림

모델: Claude 3 Haiku
리전: us-east-1
Quota Code: L-8CE99163
이전 리밋: 6000 tokens/minute
현재 리밋: 3000 tokens/minute
변경 시간: 2025-08-07 15:35:00

리밋이 3000 토큰 감소했습니다.
```

## 🔍 문제 해결

### 1. 잘못된 토큰 값이 표시되는 경우
- 스크립트가 올바른 quota code (L-8CE99163)를 사용하는지 확인(AWS Console의 Quota부분에서도 확인할수 있습니다)
- `test_token_limit.py`로 실제 값 확인

### 2. 권한 오류
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "servicequotas:GetServiceQuota",
        "servicequotas:ListServiceQuotas",
        "cloudwatch:PutMetricData",
        "cloudwatch:PutMetricAlarm",
        "sns:CreateTopic",
        "sns:Subscribe",
        "sns:Publish"
      ],
      "Resource": "*"
    }
  ]
}
```

## 📁 파일 구조

```
Bedrock_monitoring/
├── bedrock_token_monitor.py    # 메인 모니터링 스크립트
├── test_token_limit.py         # 테스트 스크립트
└── README.md                   # 이 문서
```

## 🎯 정확한 값 확인

현재 Claude 3 Haiku의 **정확한 토큰 리밋**:
- **On-demand**: 6,000 tokens/minute ✅
- **Cross-region**: 12,000 tokens/minute ✅
온디맨드 보다는 Cross-region이 보다 안전합니다.  그러나 경우에 따라서는
온디맨드로 추론하시고 장애 발생시, 다른 리전 엔드포인트로 가도록 애플리케이션 로직을 짜는 방법도 있습니다.
