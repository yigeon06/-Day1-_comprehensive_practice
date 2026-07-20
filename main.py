# ====================================================================
#
#  프로그램명 : [Practice 2] 파일 I/O, 예외 처리, Pydantic 검증 파이프라인
# 작성자 : 이건
# 작성일자   : 2026-07-20
#
# [주요 기능 및 프로그램 설명]
# 1. safe_load_csv(): try-except-finally 구조를 통한 안전한 파일 I/O 및 로깅
# 2. SalesRecord: Pydantic v2 기반 스키마 검증 (필수 필드 및 amount > 0 범위 조건)
# 3. Verification_Pipeline: raw_data 검증을 통해 유효 데이터(valid)와 오류 데이터(errors) 자동 분리
# 4. 결과 파일 저장: valid 데이터는 CSV(utf-8-sig)로, errors 데이터는 JSON(indent=4)으로 자동 내보내기
# 5. 무결성 검증: 저장된 CSV 재로딩 후 원본 valid 데이터 건수와 일치 여부(assert) 검증
# 
# ====================================================================

import asyncio
import logging
import time
from typing import Any, Dict, List
import httpx

# 로거 설정
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("PipelineLogger")

# 사용 API URL
API_URLS = {
    "weather": "https://api.open-meteo.com/v1/forecast?latitude=37.5665&longitude=126.9780&hourly=temperature_2m,precipitation_probability&forecast_days=3&timezone=Asia/Seoul",
    "country": "https://countries.dev/alpha/KOR",
    "ip_info": "http://ip-api.com/json/8.8.8.8",
}
