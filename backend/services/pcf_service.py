from fastapi import HTTPException


MATERIAL_SYNONYMS = {
    "알루미늄 잉곳": "Aluminum Sheet",
    "알루미늄": "Aluminum Sheet",
    "aluminum ingot": "Aluminum Sheet",
    "aluminum": "Aluminum Sheet",
    "구리 바": "Copper Foil",
    "동박": "Copper Foil",
    "copper bar": "Copper Foil",
    "copper foil": "Copper Foil",
}


class PCFService:
    EMISSION_FACTOR_KR = {
        "value": 0.4500,
        "unit": "tCO2eq/MWh",
        "source": "IEA 2024",
        "region": "KR",
        "category": "electricity",
    }

    @staticmethod
    def normalize_material_name(raw_name: str) -> str:
        """소재명을 표준명으로 정규화한다."""
        if not raw_name:
            return raw_name
        return MATERIAL_SYNONYMS.get(raw_name.strip().lower(), raw_name)

    @staticmethod
    def calculate_pcf_emissions(data: dict):
        """
        물리적 할당 방식으로 PCF 배출량을 계산한다.
        반환값은 total_tco2eq와 계산 시점의 배출계수 스냅샷이다.
        """
        if data.get("allocationMethod", "").upper() == "ECONOMIC":
            raise HTTPException(
                status_code=400,
                detail="Rule-DB Error: ALLOC-001 - 경제적 할당 방식은 허용되지 않습니다.",
            )

        total_factory_output = data.get("totalFactoryOutput", 0)
        if total_factory_output is None or total_factory_output <= 0:
            raise HTTPException(
                status_code=400,
                detail="공장 총 생산량은 0보다 커야 합니다. 올바른 생산 데이터를 입력해 주세요.",
            )

        weight_ratio = data["targetLineOutput"] / total_factory_output
        time_correction = data["lineRetentionTime"] / 24
        allocated_power = data["totalFactoryPower"] * weight_ratio * time_correction

        ef = PCFService.EMISSION_FACTOR_KR
        total_tco2eq = allocated_power * ef["value"]

        factor_snapshot = {
            "electricity_kr": ef["value"],
            "unit": ef["unit"],
            "source": ef["source"],
            "region": ef["region"],
            "category": ef["category"],
            "allocation": {
                "weight_ratio": round(weight_ratio, 6),
                "time_correction": round(time_correction, 6),
                "allocated_power": round(allocated_power, 6),
            },
        }

        return round(total_tco2eq, 4), factor_snapshot
