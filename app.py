import spaces
import gradio as gr
from main import app as fastapi_app

@spaces.GPU
def gpu_ping():
    return "Ready"

with gr.Blocks() as demo:
    gr.Button("Zain").click(gpu_ping)

demo.launch(server_name="0.0.0.0", server_port=7860, app=fastapi_app, ssr_mode=False)
