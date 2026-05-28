FROM python:3.9-slim

WORKDIR /app

# 의존성 설치 (requirements.txt가 있을 경우)
COPY requirements.txt* ./
RUN if [ -f requirements.txt ]; then pip install --no-cache-dir -r requirements.txt; fi

# 소스 코드 복사
COPY . .

# 에이전트 실행 (main.py 가동)
CMD ["python", "main.py"]
