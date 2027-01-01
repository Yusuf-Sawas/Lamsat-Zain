import spaces
import gradio as gr
import uvicorn
import threading
import httpx
from fastapi import Request, Response
from main import app as fastapi_app

def start_api():
    uvicorn.run(fastapi_app, host="127.0.0.1", port=8000)

threading.Thread(target=start_api, daemon=True).start()

@spaces.GPU
def gpu_ping():
    return "Ready"

with gr.Blocks() as demo:
    gr.HTML("<script>window.location.replace('/zain/');</script>")
    gr.Button("Zain").click(gpu_ping)

demo.launch(server_name="0.0.0.0", server_port=7860, app_kwargs={"routes": fastapi_app.routes})
