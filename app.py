import spaces
import gradio as gr
from main import app as fastapi_app

with gr.Blocks() as demo:
    @spaces.GPU
    def check():
        return "OK"

app = gr.mount_gradio_app(fastapi_app, demo, path="/gradio")
