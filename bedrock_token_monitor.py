#!/usr/bin/env python3
"""
Bedrock Token Limit Monitor
Claude 3 Haiku 모델의 토큰 리밋을 모니터링하고 변경 시 알람을 발송합니다.
"""

import boto3
import json
import time
from datetime import datetime
from botocore.exceptions import ClientError

region = "ap-northeast-2"


class BedrockTokenMonitor:
    def __init__(self, region=region):
        self.region = region
        self.quotas_client = boto3.client("service-quotas", region_name=region)
        self.cloudwatch = boto3.client("cloudwatch", region_name=region)
        self.sns = boto3.client("sns", region_name=region)

        # Claude 3 Haiku 관련 설정
        self.model_name = "Claude 3 Haiku"
        self.quota_code = None
        self.sns_topic_arn = None

    def find_haiku_quota_code(self):
        """Claude 3 Haiku의 quota code를 찾습니다."""
        # 1차: 알려진 Claude 3 Haiku quota code 시도 (정확한 값 순서로)
        known_haiku_codes = [
            (
                "L-8CE99163",
                "On-demand model inference tokens per minute for Anthropic Claude 3 Haiku",
            ),
            (
                "L-DCADBC78",
                "Cross-region model inference tokens per minute for Anthropic Claude 3 Haiku",
            ),
        ]

        print("=== Claude 3 Haiku Quota 검색 중 ===")
        for quota_code, description in known_haiku_codes:
            try:
                response = self.quotas_client.get_service_quota(
                    ServiceCode="bedrock", QuotaCode=quota_code
                )
                quota_name = response["Quota"]["QuotaName"]
                quota_value = int(response["Quota"]["Value"])
                print(
                    f"✅ {description}: {quota_value} tokens/minute (Code: {quota_code})"
                )

                # 첫 번째로 찾은 토큰 관련 quota 사용
                if "token" in quota_name.lower() and "minute" in quota_name.lower():
                    self.quota_code = quota_code
                    print(
                        f"🎯 선택된 quota: {quota_name} = {quota_value} tokens/minute"
                    )
                    return True
            except ClientError as e:
                print(f"❌ {quota_code} 조회 실패: {e}")
                continue

        # 2차: 동적 검색
        print("\n=== 동적 검색 시작 ===")
        try:
            response = self.quotas_client.list_service_quotas(ServiceCode="bedrock")

            # Claude 3 Haiku 정확한 매칭
            for quota in response["Quotas"]:
                quota_name = quota["QuotaName"].lower()
                if (
                    "claude" in quota_name
                    and "haiku" in quota_name
                    and "token" in quota_name
                    and "minute" in quota_name
                ):
                    self.quota_code = quota["QuotaCode"]
                    print(
                        f"Found Haiku quota: {quota['QuotaName']} (Code: {self.quota_code})"
                    )
                    return True

            # 일반적인 토큰 리밋 찾기 (fallback)
            print("⚠️  Claude 3 Haiku를 찾을 수 없어 일반 토큰 quota 사용")
            for quota in response["Quotas"]:
                quota_name = quota["QuotaName"].lower()
                if "token" in quota_name and "minute" in quota_name:
                    self.quota_code = quota["QuotaCode"]
                    print(
                        f"Using general token quota: {quota['QuotaName']} (Code: {self.quota_code})"
                    )
                    return True

            print("❌ 토큰 관련 quota를 찾을 수 없습니다.")
            return False

        except ClientError as e:
            print(f"❌ Quota 조회 오류: {e}")
            return False

    def get_current_token_limit(self):
        """현재 토큰 리밋을 조회합니다."""
        if not self.quota_code:
            if not self.find_haiku_quota_code():
                return None

        try:
            response = self.quotas_client.get_service_quota(
                ServiceCode="bedrock", QuotaCode=self.quota_code
            )
            return int(response["Quota"]["Value"])

        except ClientError as e:
            print(f"토큰 리밋 조회 오류: {e}")
            return None

    def send_cloudwatch_metric(self, token_limit):
        """CloudWatch에 토큰 리밋 메트릭을 전송합니다."""
        try:
            self.cloudwatch.put_metric_data(
                Namespace="Bedrock/TokenLimits",
                MetricData=[
                    {
                        "MetricName": "TokenLimit",
                        "Value": token_limit,
                        "Unit": "Count",
                        "Dimensions": [
                            {"Name": "ModelName", "Value": self.model_name},
                            {"Name": "Region", "Value": self.region},
                            {"Name": "QuotaCode", "Value": self.quota_code},
                        ],
                        "Timestamp": datetime.utcnow(),
                    }
                ],
            )
            print(f"CloudWatch 메트릭 전송 완료: {token_limit} tokens")

        except ClientError as e:
            print(f"CloudWatch 메트릭 전송 오류: {e}")

    def create_sns_topic(self, topic_name="bedrock-token-alerts"):
        """SNS 토픽을 생성합니다."""
        try:
            response = self.sns.create_topic(Name=topic_name)
            self.sns_topic_arn = response["TopicArn"]
            print(f"SNS 토픽 생성 완료: {self.sns_topic_arn}")
            return True

        except ClientError as e:
            print(f"SNS 토픽 생성 오류: {e}")
            return False

    def subscribe_email(self, email_address):
        """이메일 구독을 추가합니다."""
        if not self.sns_topic_arn:
            print("SNS 토픽이 설정되지 않았습니다.")
            return False

        try:
            self.sns.subscribe(
                TopicArn=self.sns_topic_arn, Protocol="email", Endpoint=email_address
            )
            print(f"이메일 구독 추가 완료: {email_address}")
            print("이메일 확인을 통해 구독을 승인해주세요.")
            return True

        except ClientError as e:
            print(f"이메일 구독 오류: {e}")
            return False

    def create_cloudwatch_alarm(self, threshold=100):
        """CloudWatch 알람을 생성합니다."""
        if not self.sns_topic_arn:
            print("SNS 토픽이 설정되지 않았습니다.")
            return False

        try:
            alarm_name = (
                f"BedrockTokenLimit-{self.model_name.replace(' ', '')}-Below{threshold}"
            )

            self.cloudwatch.put_metric_alarm(
                AlarmName=alarm_name,
                ComparisonOperator="LessThanThreshold",
                EvaluationPeriods=1,
                MetricName="TokenLimit",
                Namespace="Bedrock/TokenLimits",
                Period=300,  # 5분
                Statistic="Average",
                Threshold=threshold,
                ActionsEnabled=True,
                AlarmActions=[self.sns_topic_arn],
                AlarmDescription=f"{self.model_name} 토큰 리밋이 {threshold} 이하로 감소했습니다.",
                Dimensions=[
                    {"Name": "ModelName", "Value": self.model_name},
                    {"Name": "Region", "Value": self.region},
                    {"Name": "QuotaCode", "Value": self.quota_code or "Unknown"},
                ],
                Unit="Count",
            )

            print(f"CloudWatch 알람 생성 완료: {alarm_name}")
            return True

        except ClientError as e:
            print(f"CloudWatch 알람 생성 오류: {e}")
            return False

    def send_alert(self, current_limit, previous_limit=None):
        """알람을 발송합니다."""
        if not self.sns_topic_arn:
            return

        if previous_limit:
            message = f"""
Bedrock 토큰 리밋 변경 알림

모델: {self.model_name}
리전: {self.region}
Quota Code: {self.quota_code}
이전 리밋: {previous_limit} tokens/minute
현재 리밋: {current_limit} tokens/minute
변경 시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

리밋이 {previous_limit - current_limit} 토큰 감소했습니다.
"""
        else:
            message = f"""
Bedrock 토큰 리밋 임계값 알림

모델: {self.model_name}
리전: {self.region}
Quota Code: {self.quota_code}
현재 리밋: {current_limit} tokens/minute
알림 시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

토큰 리밋이 임계값 이하로 감소했습니다.
"""

        try:
            self.sns.publish(
                TopicArn=self.sns_topic_arn,
                Message=message,
                Subject=f"Bedrock 토큰 리밋 알림 - {self.model_name}",
            )
            print("알람 발송 완료")

        except ClientError as e:
            print(f"알람 발송 오류: {e}")

    def monitor_loop(self, interval=300, threshold=100):
        """토큰 리밋을 주기적으로 모니터링합니다."""
        print(f"토큰 리밋 모니터링 시작 (간격: {interval}초, 임계값: {threshold})")

        previous_limit = None

        while True:
            try:
                current_limit = self.get_current_token_limit()

                if current_limit is not None:
                    print(
                        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 현재 토큰 리밋: {current_limit}"
                    )

                    # CloudWatch 메트릭 전송
                    self.send_cloudwatch_metric(current_limit)

                    # 리밋 변경 감지
                    if previous_limit is not None and current_limit != previous_limit:
                        print(
                            f"🚨 토큰 리밋 변경 감지: {previous_limit} -> {current_limit}"
                        )
                        self.send_alert(current_limit, previous_limit)

                    # 임계값 이하 감지
                    elif current_limit <= threshold:
                        print(
                            f"⚠️  토큰 리밋이 임계값({threshold}) 이하입니다: {current_limit}"
                        )
                        self.send_alert(current_limit)

                    previous_limit = current_limit

                time.sleep(interval)

            except KeyboardInterrupt:
                print("\n모니터링을 중단합니다.")
                break
            except Exception as e:
                print(f"모니터링 오류: {e}")
                time.sleep(interval)


def main():
    """메인 함수"""
    import argparse

    parser = argparse.ArgumentParser(description="Bedrock Token Limit Monitor")
    parser.add_argument("--region", default=region, help="AWS 리전")
    parser.add_argument("--email", help="알림 받을 이메일 주소")
    parser.add_argument(
        "--threshold", type=int, default=100, help="알람 임계값 (기본: 100)"
    )
    parser.add_argument(
        "--interval", type=int, default=300, help="모니터링 간격 (초, 기본: 300)"
    )
    parser.add_argument(
        "--setup-only", action="store_true", help="설정만 수행하고 종료"
    )

    args = parser.parse_args()

    # 모니터 초기화
    monitor = BedrockTokenMonitor(region=args.region)

    # SNS 토픽 생성
    if not monitor.create_sns_topic():
        print("SNS 토픽 생성에 실패했습니다.")
        return

    # 이메일 구독 추가
    if args.email:
        monitor.subscribe_email(args.email)

    # CloudWatch 알람 생성
    monitor.create_cloudwatch_alarm(threshold=args.threshold)

    if args.setup_only:
        print("설정 완료. 모니터링을 시작하려면 --setup-only 옵션 없이 실행하세요.")
        return

    # 모니터링 시작
    monitor.monitor_loop(interval=args.interval, threshold=args.threshold)


if __name__ == "__main__":
    main()
