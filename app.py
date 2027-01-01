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
    gr.Button("Zain").click(gpu_ping)

demo.launch(server_name="0.0.0.0", server_port=7860, prevent_thread_lock=True)

@demo.app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy(request: Request, path: str):
    if path.startswith("gradio_api") or path.startswith("assets") or path.startswith("theme"):
        return Response(status_code=404)
    async with httpx.AsyncClient() as client:
        url = f"http://127.0.0{path}"
        if request.url.query:
            url += f"?{request.url.query}"
        resp = await client.request(
            request.method,
            url,
            headers={k: v for k, v in request.headers.items() if k.lower() != "host"},
            content=await request.body(),
            follow_redirects=False
        )
        return Response(content=resp.content, status_code=resp.status_code, headers=dict(resp.headers))

import time
while True:
    time.sleep(3600)
