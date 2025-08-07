#!/usr/bin/env python3
"""
리전별 Claude 3 Haiku 토큰 리밋 확인 스크립트
"""

import boto3
from botocore.exceptions import ClientError

def check_region_quotas():
    """주요 리전별로 Claude 3 Haiku quota 확인"""
    
    # Bedrock이 지원되는 주요 리전들
    regions = [
        'us-east-1',      # 버지니아 북부
        'us-west-2',      # 오레곤
        'ap-northeast-1', # 도쿄
        'ap-northeast-2', # 서울
        'ap-southeast-1', # 싱가포르
        'ap-southeast-2', # 시드니
        'eu-west-1',      # 아일랜드
        'eu-central-1',   # 프랑크푸르트
    ]
    
    quota_codes = [
        ("L-8CE99163", "On-demand tokens/minute"),
        ("L-DCADBC78", "Cross-region tokens/minute"),
        ("L-2DC80978", "On-demand requests/minute"),
    ]
    
    print("🌍 리전별 Claude 3 Haiku Quota 확인")
    print("=" * 80)
    
    for region in regions:
        print(f"\n📍 {region} 리전:")
        
        try:
            quotas_client = boto3.client('service-quotas', region_name=region)
            
            for quota_code, description in quota_codes:
                try:
                    response = quotas_client.get_service_quota(
                        ServiceCode='bedrock',
                        QuotaCode=quota_code
                    )
                    value = int(response['Quota']['Value'])
                    print(f"  ✅ {description}: {value:,}")
                    
                except ClientError as e:
                    if 'NoSuchResourceException' in str(e):
                        print(f"  ❌ {description}: 지원되지 않음")
                    else:
                        print(f"  ⚠️  {description}: 오류 - {e}")
                        
        except ClientError as e:
            print(f"  ❌ 리전 접근 오류: {e}")
        except Exception as e:
            print(f"  ❌ 예상치 못한 오류: {e}")

def get_current_region():
    """현재 설정된 AWS 리전 확인"""
    print("🔍 현재 AWS 설정 확인")
    print("=" * 50)
    
    # 1. AWS CLI 설정에서 리전 확인
    try:
        import subprocess
        result = subprocess.run(['aws', 'configure', 'get', 'region'], 
                              capture_output=True, text=True)
        if result.returncode == 0 and result.stdout.strip():
            cli_region = result.stdout.strip()
            print(f"📋 AWS CLI 기본 리전: {cli_region}")
        else:
            print("📋 AWS CLI 기본 리전: 설정되지 않음")
    except:
        print("📋 AWS CLI 기본 리전: 확인 불가")
    
    # 2. 환경변수에서 리전 확인
    import os
    env_region = os.environ.get('AWS_DEFAULT_REGION') or os.environ.get('AWS_REGION')
    if env_region:
        print(f"🌐 환경변수 리전: {env_region}")
    else:
        print("🌐 환경변수 리전: 설정되지 않음")
    
    # 3. boto3 세션에서 리전 확인
    try:
        session = boto3.Session()
        boto3_region = session.region_name
        if boto3_region:
            print(f"🐍 boto3 세션 리전: {boto3_region}")
        else:
            print("🐍 boto3 세션 리전: 설정되지 않음")
    except:
        print("🐍 boto3 세션 리전: 확인 불가")
    
    # 4. STS로 현재 사용 중인 리전 확인 (간접적)
    try:
        sts = boto3.client('sts')
        identity = sts.get_caller_identity()
        arn = identity.get('Arn', '')
        if ':' in arn:
            # ARN에서 리전 정보 추출 시도
            arn_parts = arn.split(':')
            if len(arn_parts) > 3:
                arn_region = arn_parts[3]
                if arn_region:
                    print(f"🔐 STS ARN 리전: {arn_region}")
    except:
        pass

if __name__ == "__main__":
    get_current_region()
    print("\n")
    check_region_quotas()
