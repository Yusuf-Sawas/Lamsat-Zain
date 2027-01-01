import gradio as gr
import spaces

from main import app


@spaces.GPU
def run_gpu():
    return "ok"


with gr.Blocks() as demo:
    output = gr.Textbox(label="GPU status")
    gr.Button("Run GPU check").click(fn=run_gpu, outputs=output)


app = gr.mount_gradio_app(app, demo, path="/gradio")
