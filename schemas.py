# ====================================================================
#
#  프로그램명 : [Day 1] 종합 실습
# 작성자 : 이건
# 작성일자   : 2026-07-20
#
# [주요 기능 및 프로그램 설명]
# Pydantic v2 스키마 정의
#
# ====================================================================

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict

# Open-Meteo (서울 3일 시간대별 기온·강수확률)
class WeatherRecord(BaseModel):
    latitude: float = Field(ge=-90, le=90, description="위도")
    longitude: float = Field(ge=-180, le=180, description="경도")
    time: datetime
    temperature_2m: float = Field(
        ge=-50,
        le=60,
        description="기온(℃)"
    )
    precipitation_probability: int = Field(
        ge=0,
        le=100,
        description="강수확률(%)"
    )


# Countries.dev (한국 국가 정보)
class CountryRecord(BaseModel):
    model_config = ConfigDict(extra='ignore')

    name: str = Field(min_length=1, description="국가명 (common name)")
    capital: Optional[str] = Field(default="Unknown", description="수도 이름")
    population: int = Field(..., ge=0, description="인구수 (0 이상)")
    area: float = Field(..., ge=0.0, description="면적 (0 이상)")


# ip-api (IP 기반 지역 정보)
class IPRecord(BaseModel):
    model_config = ConfigDict(extra='ignore', populate_by_name=True)

    status: str = Field(..., description="요청 상태 (success / fail)")
    ip: str = Field(alias="query", description="조회한 IP 주소 (API 키: query)")
    country: str = Field(min_length=1, description="IP 소속 국가")
    city: str = Field(default="Unknown", description="도시명")
    lat: float = Field(..., ge=-90.0, le=90.0, description="위도")
    lon: float = Field(..., ge=-180.0, le=180.0, description="경도")    