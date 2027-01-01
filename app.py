import spaces
import gradio as gr
import uvicorn
import threading
import httpx
from fastapi import FastAPI, Request, Response
from main import app as fastapi_app

def start_api():
    uvicorn.run(fastapi_app, host="127.0.0.1", port=8000)

threading.Thread(target=start_api, daemon=True).start()

@spaces.GPU
def gpu_ping():
    return "Ready"

proxy_app = FastAPI()

@proxy_app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy(request: Request, path: str):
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
        excluded = {"content-encoding", "transfer-encoding", "content-length"}
        headers = {k: v for k, v in resp.headers.items() if k.lower() not in excluded}
        return Response(content=resp.content, status_code=resp.status_code, headers=headers)

with gr.Blocks(css="body, .gradio-container {margin:0 !important; padding:0 !important; max-width:100% !important;} footer {display:none !important;}") as demo:
    gr.HTML('<iframe src="/zain/" style="position:fixed; top:0; left:0; width:100vw; height:100vh; border:none; z-index:9999;"></iframe>')
    gr.Button("Zain", visible=False).click(gpu_ping)

demo.launch(server_name="0.0.0.0", server_port=7860, app_kwargs={"routes": proxy_app.routes})
