import spaces
import uvicorn

from main import app


if __name__ == "__main__":
    @spaces.GPU
    def dummy():
        pass

    uvicorn.run(app, host="0.0.0.0", port=7860)
