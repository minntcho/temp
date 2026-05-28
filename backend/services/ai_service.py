from typing import Optional, Tuple


class AIService:
    @staticmethod
    def normalize_material(raw_input: str) -> Tuple[Optional[str], Optional[str]]:
        """
        입력 소재명을 표준 소재명으로 정규화한다.
        정규화에 실패하면 협력사에 전달할 RFI 초안을 반환한다.
        """
        if not raw_input:
            return None, "소재명이 비어 있습니다. 사용한 원자재명을 입력해 주세요."

        normalized_key = raw_input.strip().lower()
        normalization_map = {
            "알루미늄 잉곳": "Aluminum Sheet",
            "알루미늄": "Aluminum Sheet",
            "aluminum ingot": "Aluminum Sheet",
            "aluminum": "Aluminum Sheet",
            "구리 바": "Copper Foil",
            "동박": "Copper Foil",
            "copper bar": "Copper Foil",
            "copper foil": "Copper Foil",
            "cell assembly": "Battery Cell",
            "battery cell": "Battery Cell",
            "natural graphite": "Anode Material",
            "graphite": "Anode Material",
        }

        normalized = normalization_map.get(normalized_key)
        if normalized:
            return normalized, None

        rfi_template = (
            f"입력한 소재명 '{raw_input}'은 표준 소재 목록에서 확인되지 않았습니다. "
            "해당 소재의 MSDS 또는 기술 명세서를 첨부하고, 정확한 소재 성분과 용도를 보완해 주세요."
        )
        return None, rfi_template
