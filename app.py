import spaces
import gradio as gr
import uvicorn
from main import app as fastapi_app

@spaces.GPU
def gpu_ping():
    return "Ready"

with gr.Blocks() as demo:
    gr.Button("Zain").click(gpu_ping)

app = gr.mount_gradio_app(fastapi_app, demo, path="/gradio")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=7860)
