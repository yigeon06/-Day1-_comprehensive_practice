# ====================================================================
#
#  프로그램명 : [Day 1] 종합 실습
# 작성자 : 이건
# 작성일자   : 2026-07-20
#
# [주요 기능 및 프로그램 설명]
# 1. fetch_all_data(): httpx 및 asyncio 기반 비동기(Async) 병렬 API 수집 (Weather, Country, IP)
# 2. Verification_Pipeline(): Pydantic v2 기반 스키마 검증 및 유효(valid)/오류(errors) 데이터 자동 분리
# 3. WeatherRecord / CountryRecord / IPRecord: 데이터 타입, 범위(ge/le), Field Alias 및 Extra field 무시 처리
# 4. save_and_measure_all_datasets(): 검증 통과 데이터의 데이터셋별(CSV, Parquet) 자동 파일 저장 및 저장/읽기 성능 측정
# 5. test_pipeline.py: pytest 기반 Pydantic v2 스키마 단위 테스트 및 ruff 정적 코드 스타일 검사 적용
# 
# ====================================================================

import asyncio
import logging
import time
from typing import Any, Dict, List
import httpx
import pandas as pd
from pathlib import Path
from pydantic import ValidationError
from schemas import CountryRecord, IPRecord, WeatherRecord # schemas.py에 정의한 스키마

# 로거 설정
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("PipelineLogger")

# 사용 API URL
API_URLS = {
    "weather": "https://api.open-meteo.com/v1/forecast?latitude=37.5665&longitude=126.9780&hourly=temperature_2m,precipitation_probability&forecast_days=3&timezone=Asia/Seoul",
    "country": "https://countries.dev/alpha/KOR",
    "ip_info": "http://ip-api.com/json/8.8.8.8",
}

# -------------------------------------------------------------------
# 1) 단일 API 호출 비동기 함수
# -------------------------------------------------------------------
async def fetch_api(client: httpx.AsyncClient, name: str, url: str) -> Dict[str, Any] :
    try:
        # GET 요청을 통해 응답 대기(10초 제한)
        response = await client.get(url, timeout=10.0)

        # HTTP 요청이 실패했는지 확인 -> 실패시 예외 처리
        response.raise_for_status()

        logger.info(f"[{name}] API 수집 성공 (Status: {response.status_code})")
        return {"name": name, "data": response.json(), "error": None}
    
    except Exception as e:
        logger.error(f"[{name}] API 수집 실패: {e}")
        return {"name": name, "data": None, "error": str(e)}


# -------------------------------------------------------------------
# 2) 전체 API 동시 수집 비동기 함수
# -------------------------------------------------------------------
async def fetch_all_data() -> List[Dict[str, Any]]:
    async with httpx.AsyncClient() as client:
        # 병렬 Api 호출을 위한 작업문 작성
        tasks = [fetch_api(client, name, url) for name, url in API_URLS.items()]
        
        # 리스트로 묶여있던 작업문을 풀어, 동시에 발송
        return await asyncio.gather(*tasks, return_exceptions=True)



# -------------------------------------------------------------------
# 3) 검증 파이프라인 (valid / errors 분리)
# -------------------------------------------------------------------
def Verification_Pipeline(raw_results: list[dict]):
    valid = []
    errors = []

    # API 응답 결과를 이름 기준으로 딕셔너리화
    data_map = {i["name"]: i["data"] for i in raw_results if i.get("data")}

    # -------------------------------------------------------------------
    # 3-1) Open-Meteo 날씨 정보 검증
    # -------------------------------------------------------------------
    if "weather" in data_map:
        weather_raw = data_map["weather"]

        lat = weather_raw.get("latitude")
        lon = weather_raw.get("longitude")
        hourly = weather_raw.get("hourly", {})

        times = hourly.get("time", [])
        temps = hourly.get("temperature_2m", [])
        precips = hourly.get("precipitation_probability", [])

        # 시간대별 행(row) 조합
        for i in range(len(times)):
            row = {
                "latitude": lat,
                "longitude": lon,
                "time": times[i],
                "temperature_2m": temps[i],
                "precipitation_probability": precips[i],
            }
            try:
                # Pydantic v2 모델 변환 및 타입/범위 검증
                record = WeatherRecord(**row)
                valid.append({"type": "weather", "data": record.model_dump()})

            except ValidationError as e:
                logger.warning(
                    f"[WeatherRecord] {i}번째 행 타입/범위 오류 발생"
                )
                errors.append(
                    {"type": "weather", "row": i, "raw": row, "error": e.errors()}
                )
    
    # -------------------------------------------------------------------
    # 3-2) Countries.dev 국가 정보 검증
    # -------------------------------------------------------------------
    if "country" in data_map:
        country_raw = data_map["country"].copy()
        
        # name이 딕셔너리 형태일 경우 'common' 이름 추출
        if isinstance(country_raw.get("name"), dict):
            country_raw["name"] = country_raw["name"].get("common", "")

        try:
            record = CountryRecord(**country_raw)
            valid.append({"type": "country", "data": record.model_dump()})
        except ValidationError as e:
            logger.warning("[CountryRecord] 국가 정보 검증 오류 발생")
            errors.append(
                {"type": "country", "raw": country_raw, "error": e.errors()}
            )
    

    # -------------------------------------------------------------------
    # 3-3) ip-api IP 위치 정보 검증
    # -------------------------------------------------------------------
    if "ip_info" in data_map:
        ip_raw = data_map["ip_info"]
        try:
            record = IPRecord(**ip_raw)
            valid.append({"type": "ip_info", "data": record.model_dump()})
        except ValidationError as e:
            logger.warning("[IPRecord] IP 정보 검증 오류 발생")
            errors.append({"type": "ip_info", "raw": ip_raw, "error": e.errors()})

    logger.info(
        f"검증 파이프라인 종료 - 유효(valid): {len(valid)}건, 오류(errors): {len(errors)}건"
    )
    return valid, errors


# -------------------------------------------------------------------
# 4) CSV 및 Parquet 저장 + 성능 측정 함수
# -------------------------------------------------------------------
def save_and_measure_all_datasets(valid_data: list[dict]):
    # valid_data에 존재하는 모든 데이터 유형(weather, country, ip_info)을
    # 각각의 폴더에 CSV와 Parquet 형식으로 저장하고 저장/읽기 성능을 측정

    # 저장할 데이터 타입과 폴더명 매핑
    target_types = {
        "weather": "weather",
        "country": "country",
        "ip_info": "ip",
    }

    print("\n==========================================")
    print("=== CSV vs Parquet 저장 및 성능 비교 ===")
    print("==========================================")

    for data_type, folder_name in target_types.items():
        # 해당 타입의 데이터만 추출
        extracted_list = [
            item["data"] for item in valid_data if item.get("type") == data_type
        ]

        if not extracted_list:
            logger.warning(f"[{data_type}] 저장할 데이터가 없습니다.")
            continue

        df = pd.DataFrame(extracted_list)

        # 저장 폴더 생성 (weather/, country/, ip/)
        save_dir = Path(folder_name)
        save_dir.mkdir(exist_ok=True)

        csv_path = save_dir / f"{folder_name}_valid.csv"
        parquet_path = save_dir / f"{folder_name}_valid.parquet"

        print(f"\n📂 [{data_type.upper()}] 데이터 저장 중... (총 {len(df)}건)")

        # -----------------------------------------------------------
        # CSV 및 Parquet 저장 및 읽기
        # -----------------------------------------------------------
        t0 = time.perf_counter()
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        csv_write_time = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        _ = pd.read_csv(csv_path)
        csv_read_time = (time.perf_counter() - t0) * 1000

        csv_size = csv_path.stat().st_size

        t0 = time.perf_counter()
        df.to_parquet(parquet_path, index=False, engine="pyarrow")
        parquet_write_time = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        _ = pd.read_parquet(parquet_path, engine="pyarrow")
        parquet_read_time = (time.perf_counter() - t0) * 1000

        parquet_size = parquet_path.stat().st_size

        # -----------------------------------------------------------
        # 결과 출력
        # -----------------------------------------------------------
        print(
            f"  1. [CSV]     - 크기: {csv_size:,} Bytes | 쓰기: {csv_write_time:.2f} ms | 읽기: {csv_read_time:.2f} ms"
        )
        print(
            f"  2. [Parquet] - 크기: {parquet_size:,} Bytes | 쓰기: {parquet_write_time:.2f} ms | 읽기: {parquet_read_time:.2f} ms"
        )

    print("\n==========================================\n")





if __name__ == "__main__":
    start_time = time.perf_counter()
    logger.info("비동기 API 수집 시작...")

    # 전체 API 동시 수집
    raw_results = asyncio.run(fetch_all_data())

    elapsed_time = time.perf_counter() - start_time
    logger.info(f"비동기 API 수집 완료! (소요 시간: {elapsed_time:.3f}초)")

    # 수집 결과 확인
    for res in raw_results:
        print(f"\n--- API: {res['name']} ---")
        if res["data"]:
            # 데이터 일부만 출력 확인
            keys = list(res["data"].keys())[:5]
            print(f"수집 성공! 주요 키(Key) 목록: {keys}")
        else:
            print(f"수집 실패: {res['error']}")
    

    # 1) 비동기 API 수집 실행
    logger.info("비동기 API 수집 시작...")
    raw_results = asyncio.run(fetch_all_data())

    # 2) Pydantic v2 검증 파이프라인 실행
    logger.info("Pydantic v2 검증 실행...")
    valid_data, error_data = Verification_Pipeline(raw_results)

    # 결과 출력
    print("\n=== 검증 파이프라인 결과 ===")
    print(f"✅ 검증 성공 건수 (valid): {len(valid_data)}건")
    print(f"❌ 검증 실패 건수 (errors): {len(error_data)}건")

    if valid_data:
        print(f"\n[샘플 성공 데이터]: {valid_data[0]}")


    save_and_measure_all_datasets(valid_data)

