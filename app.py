import spaces
import gradio as gr
import uvicorn
import threading
from main import app as fastapi_app

def start_api():
    uvicorn.run(fastapi_app, host="127.0.0.1", port=8000)

threading.Thread(target=start_api, daemon=True).start()

@spaces.GPU
def gpu_ping():
    return "Ready"

with gr.Blocks() as demo:
    gr.HTML('<iframe src="http://127.0.0.1:8000" style="width:100%; height:100vh; border:none;"></iframe>')

demo.launch(server_name="0.0.0.0", server_port=7860)
