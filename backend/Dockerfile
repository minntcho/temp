FROM python:3.9-slim

# 시스템 의존성 설치 (필요시)
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 의존성 설치
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 소스 코드 복사
COPY . .

# FastAPI 컨테이너 내부 실행 포트 명시
EXPOSE 8000

# uvicorn 가동 포트를 8000으로 지정
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]