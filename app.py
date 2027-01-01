import gradio as gr
import spaces

from main import app


@spaces.GPU
def dummy():
    return "ZeroGPU is ready."


with gr.Blocks() as demo:
    result = gr.Textbox(label="Status")
    gr.Button("Run GPU function").click(fn=dummy, outputs=result)

app = gr.mount_gradio_app(app, demo, path="/gradio")
