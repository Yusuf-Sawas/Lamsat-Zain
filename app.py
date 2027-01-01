import spaces
import gradio as gr
from main import app as fastapi_app

@spaces.GPU
def gpu_ping():
    return "Ready"

with gr.Blocks() as demo:
    gr.Button("Zain").click(gpu_ping)

app = gr.mount_gradio_app(fastapi_app, demo, path="/gradio")
