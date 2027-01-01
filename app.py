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

with gr.Blocks(css="body, .gradio-container {margin:0 !important; padding:0 !important; max-width:100% !important;} footer {display:none !important;}") as demo:
    gr.HTML('<iframe src="/zain" style="position:fixed; top:0; left:0; width:100vw; height:100vh; border:none; z-index:9999;"></iframe>')
    gr.Button("Zain", visible=False).click(gpu_ping)

fastapi_app.mount("/zain", fastapi_app)
demo.launch(server_name="0.0.0.0", server_port=7860, app_kwargs={"routes": fastapi_app.routes})
