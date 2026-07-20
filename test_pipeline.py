# ====================================================================
#
#  프로그램명 : [Day 1] 종합 실습
# 작성자 : 이건
# 작성일자   : 2026-07-20
#
# [주요 기능 및 프로그램 설명]
# Pydantic v2 스키마 및 파이프라인 검증 테스트
#
# ====================================================================

from datetime import datetime
import pytest
from pydantic import ValidationError
from schemas import CountryRecord, IPRecord, WeatherRecord


# -------------------------------------------------------------------
# 1) WeatherRecord 검증 테스트
# -------------------------------------------------------------------
def test_weather_record_valid():
    """정상 날씨 데이터 검증"""
    valid_data = {
        "latitude": 37.5665,
        "longitude": 126.9780,
        "time": "2026-07-20T12:00:00",
        "temperature_2m": 25.5,
        "precipitation_probability": 20,
    }
    record = WeatherRecord(**valid_data)
    assert record.latitude == 37.5665
    assert record.temperature_2m == 25.5
    assert isinstance(record.time, datetime)


def test_weather_record_invalid_temperature():
    """기온 범위 초과(-50 ~ 60℃) 시 ValidationError 발생 검증"""
    invalid_data = {
        "latitude": 37.5665,
        "longitude": 126.9780,
        "time": "2026-07-20T12:00:00",
        "temperature_2m": 99.0,  # 범위 초과
        "precipitation_probability": 10,
    }
    with pytest.raises(ValidationError):
        WeatherRecord(**invalid_data)


# -------------------------------------------------------------------
# 2) CountryRecord 검증 테스트
# -------------------------------------------------------------------
def test_country_record_valid():
    """정상 국가 정보 검증 및 ConfigDict(extra='ignore') 테스트"""
    data = {
        "name": "South Korea",
        "capital": "Seoul",
        "population": 51780579,
        "area": 100210.0,
        "extra_field": "ignored",  # 정의되지 않은 필드는 자동 무시
    }
    record = CountryRecord(**data)
    assert record.name == "South Korea"
    assert record.capital == "Seoul"


# -------------------------------------------------------------------
# 3) IPRecord 검증 테스트
# -------------------------------------------------------------------
def test_ip_record_alias():
    """ip-api 응답의 'query' 키가 'ip' 필드로 정상 매핑(Alias)되는지 검증"""
    ip_data = {
        "status": "success",
        "query": "8.8.8.8",
        "country": "United States",
        "city": "Ashburn",
        "lat": 39.03,
        "lon": -77.5,
    }
    record = IPRecord(**ip_data)
    assert record.ip == "8.8.8.8"
    assert record.country == "United States"