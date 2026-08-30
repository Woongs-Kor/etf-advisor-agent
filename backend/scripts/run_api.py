"""FastAPI 개발 서버 실행. 실행 후 http://localhost:8001/docs 에서 바로 테스트 가능."""

import uvicorn

if __name__ == "__main__":
    uvicorn.run("src.api.main:app", host="0.0.0.0", port=8001, reload=True)
